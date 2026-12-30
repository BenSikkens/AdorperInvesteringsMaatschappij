"""Parser of the custom indicator language.

The language is described in ``docs/en/indicator-language.md``. A script is read with
Python's own :mod:`ast` module, which only parses and never runs anything, and then
copied node by node into the small tree defined here. Only what the language has is
copied; everything else is refused with a plain-language message and the line number.
So nothing outside the language can reach the interpreter.

No Qt and no database.
"""

from __future__ import annotations

import ast
import math
from dataclasses import dataclass

#: Limits of a script, so that no script can keep the app busy for long.
MAX_CHARACTERS = 4000
MAX_LINES = 100
MAX_OPERATIONS = 300
MAX_DEPTH = 60
MAX_OUTPUTS = 4
MAX_LEVELS = 4
MAX_LABEL = 40
MAX_PERIOD = 1000
#: The periods of all functions together.
MAX_DAYS = 5000

#: The names of the prices a script can use.
PRICE_NAMES = ("open", "high", "low", "close", "volume")


@dataclass(frozen=True)
class Function:
    """What a built-in function takes.

    :param least: Fewest arguments.
    :param most: Most arguments, or ``None`` for any number.
    :param period: Which argument is a period in days, or ``None``.
    """

    least: int
    most: int | None
    period: int | None = None


#: The built-in functions of the language.
FUNCTIONS: dict[str, Function] = {
    **{name: Function(2, 2, 1)
       for name in ("sma", "ema", "rsi", "highest", "lowest", "total", "stdev")},
    **{name: Function(1, 2, 1) for name in ("previous", "change")},
    **{name: Function(1, 1, 0) for name in ("atr", "adx")},
    **{name: Function(1, 1) for name in ("abs", "sqrt", "log")},
    **{name: Function(2, None) for name in ("min", "max")},
    "obv": Function(0, 0),
}

#: The statements that draw something; they are not functions.
OUTPUTS = ("line", "panel")
LEVEL = "level"
RESERVED = frozenset((*PRICE_NAMES, *FUNCTIONS, *OUTPUTS, LEVEL))


class ScriptError(ValueError):
    """A script that is not in the language.

    :param message: What is wrong, in plain words.
    :param line: The line it is on, counted from 1; ``None`` for the script as a whole.
    """

    def __init__(self, message: str, line: int | None = None) -> None:
        """Keep the message and the line."""
        super().__init__(f"Line {line}: {message}" if line else message)
        self.message = message
        self.line = line


@dataclass(frozen=True)
class Number:
    """A number written in the script."""

    value: float


@dataclass(frozen=True)
class Name:
    """A price or a name given earlier in the script."""

    name: str


@dataclass(frozen=True)
class Unary:
    """``-x`` or ``not x``."""

    operator: str
    operand: Node


@dataclass(frozen=True)
class Binary:
    """Two values with an operator between them: arithmetic, comparison, ``and``, ``or``."""

    operator: str
    left: Node
    right: Node


@dataclass(frozen=True)
class Choose:
    """``yes if condition else no``."""

    condition: Node
    yes: Node
    no: Node


@dataclass(frozen=True)
class Call:
    """A call of a built-in function.

    :param function: A key of :data:`FUNCTIONS`.
    :param arguments: The values; a period is already a :class:`Number` here.
    """

    function: str
    arguments: tuple[Node, ...]


Node = Number | Name | Unary | Binary | Choose | Call


@dataclass(frozen=True)
class Assign:
    """``name = expression``."""

    name: str
    value: Node
    line: int


@dataclass(frozen=True)
class Output:
    """``line(values, label)`` or ``panel(values, label)``.

    :param label: The label, empty when the script gives none.
    """

    value: Node
    label: str
    line: int


@dataclass(frozen=True)
class Program:
    """A whole script.

    :param assignments: The named steps, in order.
    :param outputs: What is drawn, in order.
    :param levels: The reference lines of a panel.
    :param on_price: ``True`` when drawn on the price chart, ``False`` in its own panel.
    """

    assignments: tuple[Assign, ...]
    outputs: tuple[Output, ...]
    levels: tuple[float, ...]
    on_price: bool


_BINARY = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "**"}
_COMPARE = {ast.Lt: "<", ast.LtE: "<=", ast.Gt: ">", ast.GtE: ">=", ast.Eq: "==",
            ast.NotEq: "!="}

#: What to say about a construct of Python that the language does not have.
_NOT_ALLOWED = {
    ast.Import: "A script cannot import anything.",
    ast.ImportFrom: "A script cannot import anything.",
    ast.If: "There are no if blocks. Write: a if condition else b",
    ast.For: "There are no loops; a calculation works on all days at once.",
    ast.While: "There are no loops; a calculation works on all days at once.",
    ast.FunctionDef: "You cannot make your own functions.",
    ast.ClassDef: "You cannot make classes.",
    ast.Lambda: "You cannot make your own functions.",
    ast.Attribute: "A dot after a name is not allowed.",
    ast.Subscript: "Square brackets are not allowed. Use previous(x, n) for an earlier day.",
    ast.List: "Lists are not allowed.",
    ast.Tuple: "A comma is only allowed between the values of a function.",
    ast.Dict: "Dictionaries are not allowed.",
    ast.AugAssign: "Give each result a new name, such as: total2 = total1 + 1",
}


def parse(source: str) -> Program:
    """Read a script.

    :param source: The text of the script.
    :returns: The program.
    :raises ScriptError: If the script is not in the language.
    """
    if not isinstance(source, str):
        raise ScriptError("A script has to be text.")
    if len(source) > MAX_CHARACTERS:
        raise ScriptError(f"The script is longer than {MAX_CHARACTERS} characters.")
    if len(source.splitlines()) > MAX_LINES:
        raise ScriptError(f"The script has more than {MAX_LINES} lines.")
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        raise ScriptError(_syntax_message(exc), exc.lineno) from None
    except (ValueError, RecursionError, MemoryError):
        raise ScriptError("The script cannot be read.") from None
    return _Reader().program(tree)


def check(source: str) -> str | None:
    """Say what is wrong with a script.

    :param source: The text of the script.
    :returns: The message with its line number, or ``None`` when the script is fine.
    """
    try:
        parse(source)
    except ScriptError as exc:
        return str(exc)
    return None


def _syntax_message(exc: SyntaxError) -> str:
    """Word a syntax error of the Python parser for the investor.

    :param exc: What :func:`ast.parse` raised.
    """
    said = exc.msg or ""
    if isinstance(exc, IndentationError) or "indent" in said:
        return "Do not indent lines."
    if "never closed" in said:
        return "A bracket or a quote is opened and not closed."
    if "unmatched" in said or "does not match" in said:
        return "There is a closing bracket without an opening one."
    if "unterminated" in said:
        return "A text between quotes is not closed."
    if "expected 'else'" in said:
        return "'a if condition' also needs 'else b'."
    return "This line cannot be read. Look for a missing or extra sign, bracket or comma."


class _Reader:
    """Copy a Python syntax tree into a :class:`Program`, refusing everything else."""

    def __init__(self) -> None:
        """Start with no names."""
        self.names: set[str] = set()
        self.constants: dict[str, float] = {}
        self.operations = 0
        self.days = 0
        self.line = 1

    def fail(self, message: str) -> ScriptError:
        """Make the error for the current line.

        :param message: What is wrong.
        """
        return ScriptError(message, self.line)

    def program(self, tree: ast.Module) -> Program:
        """Read every statement.

        :param tree: The parsed script.
        """
        assignments: list[Assign] = []
        outputs: list[Output] = []
        levels: list[float] = []
        kinds: set[str] = set()
        previous_end = 0
        first_level = None
        for statement in tree.body:
            self.line = statement.lineno
            if statement.lineno <= previous_end:
                raise self.fail("Write one statement per line.")
            previous_end = statement.end_lineno or statement.lineno
            if isinstance(statement, ast.Assign):
                assignments.append(self.assignment(statement))
                continue
            call = statement.value if isinstance(statement, ast.Expr) else None
            called = (call.func.id if isinstance(call, ast.Call)
                      and isinstance(call.func, ast.Name) else None)
            if called in OUTPUTS:
                outputs.append(self.output(call, called))
                kinds.add(called)
                if len(kinds) > 1:
                    raise self.fail("Use line() or panel(), not both in one indicator.")
                if len(outputs) > MAX_OUTPUTS:
                    raise self.fail(f"An indicator draws at most {MAX_OUTPUTS} lines.")
            elif called == LEVEL:
                first_level = first_level or statement.lineno
                levels.append(self.level(call))
                if len(levels) > MAX_LEVELS:
                    raise self.fail(f"A panel has at most {MAX_LEVELS} levels.")
            elif type(statement) in _NOT_ALLOWED:
                raise self.fail(_NOT_ALLOWED[type(statement)])
            else:
                raise self.fail(
                    "A line is 'name = ...', line(...), panel(...) or level(...).")
        if not outputs:
            raise ScriptError("The script draws nothing. Add line(...) or panel(...).")
        if levels and "panel" not in kinds:
            raise ScriptError("level() only goes with panel().", first_level)
        return Program(tuple(assignments), tuple(outputs), tuple(levels), "line" in kinds)

    def assignment(self, statement: ast.Assign) -> Assign:
        """Read ``name = expression``.

        :param statement: The statement.
        """
        target = statement.targets[0]
        if len(statement.targets) != 1 or not isinstance(target, ast.Name):
            raise self.fail("Put one name before the '='.")
        name = target.id
        if name.startswith("_"):
            raise self.fail("A name starts with a letter.")
        if name in RESERVED:
            raise self.fail(f"'{name}' is already in the language; choose another name.")
        if name in self.names:
            raise self.fail(f"'{name}' already has a value; choose another name.")
        value = self.expression(statement.value, 0)
        self.names.add(name)
        if isinstance(value, Number):
            self.constants[name] = value.value
        return Assign(name, value, self.line)

    def output(self, call: ast.Call, kind: str) -> Output:
        """Read ``line(...)`` or ``panel(...)``.

        :param call: The call.
        :param kind: ``"line"`` or ``"panel"``.
        """
        if call.keywords or not 1 <= len(call.args) <= 2:
            raise self.fail(f'Write {kind}(values) or {kind}(values, "label").')
        label = ""
        if len(call.args) == 2:
            text = call.args[1]
            if not (isinstance(text, ast.Constant) and isinstance(text.value, str)):
                raise self.fail("The label is a text between quotes.")
            label = " ".join(text.value.split())
            if len(label) > MAX_LABEL:
                raise self.fail(f"A label has at most {MAX_LABEL} characters.")
        return Output(self.expression(call.args[0], 0), label, self.line)

    def level(self, call: ast.Call) -> float:
        """Read ``level(number)``.

        :param call: The call.
        """
        if call.keywords or len(call.args) != 1:
            raise self.fail("Write level(number).")
        value = self.expression(call.args[0], 0)
        if isinstance(value, Unary) and value.operator == "-":
            if isinstance(value.operand, Number):
                return -value.operand.value
        if isinstance(value, Number):
            return value.value
        raise self.fail("A level is a number.")

    def expression(self, node: ast.expr, depth: int) -> Node:
        """Read one expression.

        :param node: The Python node.
        :param depth: How deep this is inside other expressions.
        """
        self.operations += 1
        if self.operations > MAX_OPERATIONS:
            raise self.fail("The script is too long to calculate; make it simpler.")
        if depth > MAX_DEPTH:
            raise self.fail("This line is too complicated; split it in two.")
        deeper = depth + 1
        if isinstance(node, ast.Constant):
            return self.number(node.value)
        if isinstance(node, ast.Name):
            return self.name(node.id)
        if isinstance(node, ast.BinOp):
            if type(node.op) not in _BINARY:
                raise self.fail("Only +, -, *, / and ** can be used to calculate.")
            return Binary(_BINARY[type(node.op)], self.expression(node.left, deeper),
                          self.expression(node.right, deeper))
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.UAdd):
                return self.expression(node.operand, deeper)
            if isinstance(node.op, ast.USub):
                return Unary("-", self.expression(node.operand, deeper))
            if isinstance(node.op, ast.Not):
                return Unary("not", self.expression(node.operand, deeper))
            raise self.fail("This sign is not in the language.")
        if isinstance(node, ast.Compare):
            if len(node.ops) != 1:
                raise self.fail("Compare two things at a time, joined with 'and'.")
            if type(node.ops[0]) not in _COMPARE:
                raise self.fail("Compare with <, <=, >, >=, == or !=.")
            return Binary(_COMPARE[type(node.ops[0])], self.expression(node.left, deeper),
                          self.expression(node.comparators[0], deeper))
        if isinstance(node, ast.BoolOp):
            operator = "and" if isinstance(node.op, ast.And) else "or"
            result = self.expression(node.values[0], deeper)
            for other in node.values[1:]:
                result = Binary(operator, result, self.expression(other, deeper))
            return result
        if isinstance(node, ast.IfExp):
            return Choose(self.expression(node.test, deeper),
                          self.expression(node.body, deeper),
                          self.expression(node.orelse, deeper))
        if isinstance(node, ast.Call):
            return self.call(node, deeper)
        raise self.fail(_NOT_ALLOWED.get(type(node), "This is not in the language."))

    def number(self, value: object) -> Number:
        """Accept a number, and nothing else written out.

        :param value: The constant of the Python tree.
        """
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise self.fail("Only numbers can be written out; text is only for a label.")
        try:
            number = float(value)
        except OverflowError:
            number = math.inf
        if not math.isfinite(number):
            raise self.fail("This number is too large.")
        return Number(number)

    def name(self, name: str) -> Name:
        """Accept a price or a name given earlier.

        :param name: The name used.
        """
        if name in PRICE_NAMES or name in self.names:
            return Name(name)
        if name in FUNCTIONS:
            raise self.fail(f"{name} is a function: write {name}(...).")
        raise self.fail(f"'{name[:MAX_LABEL]}' has no value. Give it one on an earlier line.")

    def call(self, node: ast.Call, depth: int) -> Call:
        """Accept a call of a built-in function.

        :param node: The call.
        :param depth: How deep its arguments are.
        """
        if not isinstance(node.func, ast.Name):
            raise self.fail("Only the built-in functions can be called.")
        name = node.func.id
        if name in (*OUTPUTS, LEVEL):
            raise self.fail(f"{name}() stands on a line of its own.")
        if name not in FUNCTIONS:
            raise self.fail(f"There is no function '{name[:MAX_LABEL]}'.")
        function = FUNCTIONS[name]
        given = len(node.args)
        if node.keywords:
            raise self.fail(f"Give the values of {name}() without names and '='.")
        if given < function.least or (function.most is not None and given > function.most):
            wanted = (f"at least {function.least}" if function.most is None
                      else str(function.least) if function.least == function.most
                      else f"{function.least} or {function.most}")
            raise self.fail(f"{name}() takes {wanted} values, not {given}.")
        arguments = [self.expression(a, depth) for a in node.args]
        if function.period is not None and len(arguments) > function.period:
            arguments[function.period] = self.period(name, arguments[function.period])
        return Call(name, tuple(arguments))

    def period(self, function: str, value: Node) -> Number:
        """Accept a period: a whole number, written out or given to a name.

        :param function: The function it is for.
        :param value: The argument.
        """
        number = value.value if isinstance(value, Number) else (
            self.constants.get(value.name) if isinstance(value, Name) else None)
        if number is None or number != int(number) or not 1 <= number <= MAX_PERIOD:
            raise self.fail(
                f"The period of {function}() is a whole number from 1 to {MAX_PERIOD}.")
        self.days += int(number)
        if self.days > MAX_DAYS:
            raise self.fail(f"The periods in this script add up to more than {MAX_DAYS} days.")
        return Number(number)
