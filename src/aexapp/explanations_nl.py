"""The Dutch version of the indicator explanations (see :mod:`aexapp.explanations`).

Same indicators, in the same order, with the same fields, and the same list of words, so
:func:`aexapp.explanations.texts` can hand out either language. The texts are plain language
like the English ones: the few words that cannot be avoided ("overgekocht", "trend") are
explained in :data:`GLOSSARY`. The names of the controls on the chart stay English, because
the controls themselves are English; where a Dutch name differs, the control's name follows
in brackets.
"""

from __future__ import annotations

from aexapp.explanations import Explanation, GuideLabels

EXPLANATIONS: tuple[Explanation, ...] = (
    Explanation(
        "sma", "SMA (eenvoudig voortschrijdend gemiddelde)",
        "Het gemiddelde van de slotkoersen van de afgelopen dagen (het getal in de naam). "
        "Het strijkt de dagelijkse op- en neergaande bewegingen glad, zodat je de richting "
        "kunt zien.",
        "Het gemiddelde van de slotkoersen over de afgelopen dagen; het getal in de naam is "
        "het aantal dagen. Elke dag schuift het gemiddelde een dag op.",
        "De lijn beweegt langzamer dan de koers. Staat de koers boven de lijn, dan was de "
        "koers de laatste tijd hoger dan zijn recente gemiddelde; eronder was hij lager. "
        "Een lijn die omhoog loopt betekent dat de trend omhoog wijst, een lijn die omlaag "
        "loopt dat hij omlaag wijst.",
        "Hij kijkt alleen achteruit, dus hij draait pas nadat de koers al is gedraaid. "
        "Een langere periode geeft een gladdere maar tragere lijn.",
    ),
    Explanation(
        "ema", "EMA (exponentieel voortschrijdend gemiddelde)",
        "Zoals het eenvoudige gemiddelde, maar de laatste dagen tellen zwaarder mee, dus "
        "het reageert eerder als de koers van richting verandert.",
        "Een gemiddelde van de slotkoersen over de afgelopen dagen, waarin de nieuwste "
        "dagen zwaarder meewegen dan de oudere.",
        "Lees het zoals het eenvoudige gemiddelde: koers boven de lijn is de laatste tijd "
        "hoger dan gewoonlijk, eronder lager. Omdat het de koers dichter volgt, draait het "
        "eerder.",
        "Eerder reageren betekent ook vaker vals alarm: een korte dip kan het laten "
        "draaien terwijl de trend niet is veranderd.",
    ),
    Explanation(
        "bollinger", "Bollinger Bands",
        "Een band rond de gemiddelde koers. Hij is breed als de koers veel heeft "
        "geschommeld en smal als het rustig was. Dicht bij de bovenrand is de koers hoog "
        "vergeleken met de laatste dagen, dicht bij de onderrand is hij laag.",
        "Drie lijnen: de gemiddelde koers in het midden, en een bovenste en een onderste "
        "lijn een paar gewone dagschommelingen erboven en eronder. Het gekleurde vlak "
        "ertussen is waar de koers meestal blijft.",
        "Een koers dicht bij de bovenste lijn is hoog vergeleken met de laatste weken, "
        "dicht bij de onderste lijn is hij laag. Een band die smaller wordt betekent dat "
        "de koers rustig is geworden; een bredere band dat hij meer schommelt.",
        "Een rand raken is geen signaal om te kopen of te verkopen: in een sterke trend "
        "kan de koers lang langs een rand blijven lopen.",
    ),
    Explanation(
        "rsi", "RSI (relatieve sterkte-index)",
        "Een getal van 0 tot 100 dat recente stijgingen met recente dalingen vergelijkt. "
        "Boven 70 is de koers snel gestegen en kan hij aan een pauze toe zijn "
        "(overgekocht). Onder 30 is hij snel gedaald en kan hij aan een opleving toe zijn "
        "(oververkocht).",
        "Een getal tussen 0 en 100, getekend in een eigen paneel onder het volume. Het "
        "vergelijkt hoeveel de koers steeg op zijn stijgdagen met hoeveel hij daalde op "
        "zijn daldagen, over de afgelopen dagen (het getal in de naam).",
        "De gestippelde lijnen markeren 30 en 70. Boven 70 is de koers snel gestegen en "
        "kan hij aan een pauze toe zijn (overgekocht); onder 30 is hij snel gedaald en "
        "kan hij aan een opleving toe zijn (oververkocht). Rond 50 zijn de stijgingen en "
        "dalingen ongeveer even groot.",
        "Een koers kan in een sterke trend lang overgekocht of oververkocht blijven, dus "
        "als de lijn 70 of 30 passeert is dat een reden om beter te kijken, geen reden om "
        "te handelen.",
    ),
    Explanation(
        "macd", "MACD (convergentie en divergentie van voortschrijdende gemiddelden)",
        "Vergelijkt een snel en een traag gemiddelde van de koers. Als de blauwe lijn "
        "boven de oranje lijn komt, draait de recente trend omhoog; eronder, omlaag. De "
        "balkjes tonen het verschil tussen de twee lijnen.",
        "Het verschil tussen een snel en een traag gemiddelde van de koers (de blauwe "
        "lijn), een gladgestreken versie van dat verschil (de gestippelde oranje lijn) en "
        "balkjes die laten zien hoe ver de twee lijnen uit elkaar liggen, getekend in een "
        "paneel onderaan.",
        "Als de blauwe lijn boven de oranje lijn komt, draait de recente koersbeweging "
        "omhoog; komt hij eronder, dan omlaag. Groene balkjes boven nul en rode balkjes "
        "eronder laten zien of de blauwe lijn boven of onder de oranje ligt, en balkjes "
        "die korter worden betekenen dat de twee lijnen naar elkaar toe komen.",
        "Zoals de gemiddelden waaruit hij is opgebouwd volgt hij de koers en komt hij te "
        "laat bij keerpunten. Bij een koers die zijwaarts beweegt kruist hij vaak heen en "
        "weer zonder veel te betekenen.",
    ),
    Explanation(
        "volume", "Volumegemiddelde (Volume average)",
        "Het gemiddelde aantal aandelen dat per dag is verhandeld over de laatste dagen "
        "(het getal ernaast). Balkjes die ver boven de lijn uitsteken, oranje gemarkeerd, "
        "zijn ongewoon drukke dagen.",
        "Hoeveel aandelen per dag van eigenaar wisselden, als balkjes, met een lijn voor "
        "het gemiddelde van de laatste dagen. Een dag met meer dan twee keer het "
        "gemiddelde wordt gemarkeerd als piek.",
        "Een koersbeweging op een drukke dag wordt door veel kopers en verkopers gedragen, "
        "dus ze zegt meer dan dezelfde beweging op een rustige dag. De regel boven de "
        "grafiek toont het volume van de dag als veelvoud van het gemiddelde, en voegt "
        "het woord SPIKE toe als het meer dan twee keer zo druk is.",
        "Een drukke dag zegt niet of de koers omhoog of omlaag zal gaan. Pieken komen "
        "vaak met nieuws, of als grote beleggers op een vaste datum handelen. Een index "
        "heeft geen volume.",
    ),
    Explanation(
        "crossover", "Golden Cross en Death Cross",
        "Markeert de dagen dat een sneller gemiddelde van de slotkoers boven (Golden "
        "Cross) of onder (Death Cross) een trager gemiddelde komt. Het is een langzaam "
        "signaal dat de trend van de afgelopen maanden mogelijk draait.",
        "Twee gemiddelden van de slotkoers: een sneller over ruwweg de laatste tien weken "
        "en een trager over ruwweg de laatste veertig. Een Golden Cross is de dag dat het "
        "snellere gemiddelde boven het tragere komt, een Death Cross de dag dat het "
        "eronder komt.",
        "Een groene driehoek met de woorden Golden Cross markeert een dag waarop de trend "
        "van de afgelopen maanden van omlaag naar omhoog draaide. Een oranje driehoek met "
        "Death Cross markeert een draai van omhoog naar omlaag. De regel boven de grafiek "
        "noemt de dag. In de watchlist staat een recente kruising in de kolom Signal.",
        "De gemiddelden kijken achteruit, dus de koers is vaak al ver bewogen als de "
        "kruising verschijnt. Kruisingen zijn zeldzaam, en bij een koers die zijwaarts "
        "beweegt kunnen ze in paren komen die elkaar opheffen. Ze voorspellen de "
        "toekomst niet.",
    ),
    Explanation(
        "atr", "ATR (gemiddelde ware range)",
        "Hoeveel euro de koers gewoonlijk per dag beweegt, gemiddeld over de laatste dagen "
        "(het getal in de naam). Een hogere lijn betekent grotere schommelingen. Het zegt "
        "niet of de koers zal stijgen of dalen.",
        "Een lijn in een eigen paneel onderaan, in euro. Elke dag telt de hele afstand die "
        "de koers aflegde, van de laagste tot de hoogste koers, en een sprong ten opzichte "
        "van de vorige slotkoers telt ook mee. De lijn is het gemiddelde daarvan over de "
        "laatste dagen.",
        "Een stijgende lijn betekent dat de koers meer is gaan schommelen; een dalende lijn "
        "dat hij rustiger is geworden. Het label noemt de laatste waarde: een aandeel met "
        "een ATR van 2 euro beweegt gewoonlijk ongeveer 2 euro per dag. Sommige beleggers "
        "zetten een stop-loss (een koers waarbij ze verkopen om een verlies te beperken) "
        "een paar keer die afstand onder de huidige koers, zodat een gewone dag hem niet "
        "raakt.",
        "Het meet de grootte van de bewegingen, niet hun richting. Een hoge waarde na een "
        "grote daling of stijging is normaal en zakt weer weg. Vergelijk hem alleen met het "
        "eigen verleden van hetzelfde aandeel: een goedkoop aandeel beweegt minder euro's "
        "dan een duur aandeel.",
    ),
    Explanation(
        "adx", "ADX (trendsterkte)",
        "Een getal van 0 tot 100 dat zegt hoe sterk de trend is, of hij nu omhoog of omlaag "
        "wijst. Boven 25 heet de trend meestal sterk, eronder zwak of afwezig.",
        "Een eigen paneel onderaan met drie lijnen. De dikke zwarte lijn is de ADX zelf. De "
        "gestreepte groene lijn (+DI) laat zien hoe sterk de stijgende bewegingen zijn, de "
        "gestippelde oranje lijn (-DI) hoe sterk de dalende bewegingen zijn. Een gestreepte "
        "grijze lijn markeert 25.",
        "Een zwarte lijn boven de grijze lijn betekent dat de koers met kracht in een "
        "richting beweegt; eronder gaat de koers vooral zijwaarts. Welke richting het is: de "
        "groene lijn boven de oranje betekent omhoog, de oranje boven de groene omlaag. De "
        "regel boven de grafiek zegt strong of weak en geeft alle drie de getallen. Het "
        "getal naast het vakje is hoeveel dagen de lijnen terugkijken.",
        "De ADX meet alleen kracht, nooit richting, en hij volgt de koers, dus hij stijgt "
        "laat en zakt laat terug. Een dalende ADX betekent niet dat de koers zal draaien. "
        "Hij voorspelt de toekomst niet.",
    ),
    Explanation(
        "stochastic", "Stochastic (positie in de recente bandbreedte)",
        "Een getal van 0 tot 100 dat zegt waar de laatste slotkoers ligt tussen de laagste "
        "en de hoogste koers van de afgelopen dagen. Dicht bij 100 zit hij bovenin die "
        "bandbreedte, dicht bij 0 onderin. Boven 80 heet vaak overgekocht, onder 20 "
        "oververkocht.",
        "Een eigen paneel onderaan met twee lijnen. De dikke blauwe lijn (%K) is de positie "
        "van de slotkoers in de recente bandbreedte, over een paar dagen afgevlakt. De "
        "gestreepte oranje lijn (%D) is een trager gemiddelde van de blauwe lijn. "
        "Gestreepte grijze lijnen markeren 20 en 80.",
        "Een lijn boven 80 betekent dat de koers dicht bij zijn recente hoogste punt zit, "
        "een lijn onder 20 dicht bij zijn recente laagste punt. Als de blauwe lijn de "
        "oranje kruist, is de koers een beetje van richting veranderd; een kruising boven "
        "80 of onder 20 krijgt de meeste aandacht. De regel boven de grafiek geeft beide "
        "getallen en de woorden overbought of oversold. De drie getallen in de naam zijn de "
        "dagen van de bandbreedte, van de oranje lijn en van de afvlakking.",
        "In een sterke trend kan de koers lang boven 80 of onder 20 blijven, dus een lijn "
        "in die gebieden is een reden om beter te kijken, geen reden om te handelen. Hij "
        "beweegt snel en geeft veel valse signalen, en hij voorspelt de toekomst niet.",
    ),
    Explanation(
        "obv", "On-Balance Volume (lopend saldo van het volume)",
        "Een lopend totaal van de verhandelde aandelen. Op een dag dat de koers hoger sluit "
        "dan de dag ervoor wordt het volume van die dag erbij opgeteld; op een dag dat hij "
        "lager sluit wordt het eraf getrokken. Het idee is dat echte interesse eerder in het "
        "volume zichtbaar wordt dan in de koers.",
        "Een eigen paneel onderaan met een dikke lijn, onder dezelfde data als de "
        "koersgrafiek. De lijn begint op de eerste dag bij 0. Een dunne grijze lijn markeert "
        "0. Een index heeft geen volume, dus zijn paneel blijft leeg.",
        "Een lijn die samen met de koers stijgt, zegt dat er kopers achter de stijging zitten. "
        "Als de koers een nieuw hoogtepunt haalt maar de lijn niet, of de koers daalt terwijl "
        "de lijn stijgt, zijn de twee het oneens en is het de moeite waard beter te kijken. "
        "Alleen de richting en de vorm van de lijn tellen, niet de hoogte, want het "
        "beginpunt is willekeurig. De regel boven de grafiek geeft de waarde van de dag.",
        "Elke stijgende dag telt hetzelfde, hoe klein de beweging ook, dus een dag met enorm "
        "veel volume kan de lijn flink doen schuiven. Hij voorspelt de toekomst niet, en de "
        "twee lijnen zijn vaak weken oneens voordat er iets gebeurt, of er gebeurt niets.",
    ),
    Explanation(
        "gaps", "Opening gaps",
        "Markeert de dagen die openden boven de hoogste koers van de dag ervoor, of onder "
        "de laagste koers. In de strook tussen de twee dagen is niets verhandeld.",
        "Een gekleurd vlak op de koersgrafiek over de lege strook tussen de kaars van "
        "gisteren en die van vandaag. Een groen vlak boven de kaars van gisteren is een "
        "gap omhoog: de koers opende hoger dan hij de dag ervoor ooit stond. Een oranje "
        "vlak eronder is een gap omlaag.",
        "De regel boven de grafiek noemt de gap en geeft de grootte als percentage van de "
        "hoogste koers van gisteren (gap omhoog) of de laagste koers (gap omlaag), met de "
        "openingskoers. Een grote gap komt meestal door nieuws dat 's nachts kwam, zoals "
        "bedrijfscijfers. Veel kleine gaps zijn normaal en betekenen weinig.",
        "Een gap zegt dat er tussen twee dagen iets veranderd is, niet wat er daarna "
        "gebeurt. De koers keert vaak terug in de gap, maar niet altijd. De gegevens zijn "
        "per dag, dus de grafiek kan niet laten zien wat er overdag gebeurde.",
    ),
    Explanation(
        "patterns", "Candlestick patterns",
        "Markeert kaarsen waarvan de vorm een klassiek teken is dat de koers kan gaan draaien: "
        "doji, hammer, hanging man, shooting star en bullish en bearish engulfing.",
        "Een klein teken naast de kaars. Een groene driehoek omhoog onder de kaars helt "
        "bullish (de koers kan stijgen), een oranje driehoek omlaag erboven helt bearish (de "
        "koers kan dalen) en een grijze ruit erboven is een doji, een kaars die bijna op "
        "dezelfde koers opende en sloot, dus kopers en verkopers hielden elkaar in evenwicht. "
        "Een hammer heeft een klein lijf en een lange staart omlaag na een daling; een "
        "hanging man ziet er hetzelfde uit maar komt na een stijging; een shooting star heeft "
        "een lange staart omhoog na een stijging. Bij een engulfing bedekt het lijf van een "
        "dag het hele lijf van de dag ervoor, in de tegenovergestelde richting.",
        "De regel boven de grafiek noemt het patroon en de kant waarop het helt. Kijk naar de "
        "kaarsen eromheen en naar het volume voordat je er gewicht aan geeft: een patroon na "
        "een lange beweging, op een drukke dag, zegt meer dan een patroon midden in een "
        "zijwaartse periode.",
        "Dit zijn vuistregels uit de vorm van een of twee dagen. Veel ervan komen bij toeval "
        "voor en de koers gaat vaak door zoals hij bezig was. Een teken is een reden om beter "
        "te kijken, geen reden om te handelen.",
    ),
    Explanation(
        "support", "Support and resistance",
        "Horizontale lijnen bij koersen waar de koers eerder is gekeerd. Een supportniveau "
        "ligt onder de laatste koers: de koers daalde ernaartoe en veerde terug. Een "
        "weerstandsniveau ligt boven de laatste koers: de koers steeg ernaartoe en keerde om.",
        "Gestreepte lijnen over de koersgrafiek, groen voor support en oranje voor "
        "weerstand, elk met het woord en de koers. Ze worden gevonden uit de recente toppen "
        "en dalen van het laatste jaar: toppen en dalen die dicht bij elkaar liggen worden "
        "tot één lijn samengevoegd, en alleen de drie dichtstbijzijnde lijnen boven en "
        "onder de laatste koers worden getekend.",
        "Een lijn waar de koers al een paar keer is gekeerd is opvallender dan een lijn "
        "waar hij één keer keerde. Handelaren kijken of de koers bij een lijn weer stopt, "
        "of er doorheen breekt; een doorbroken lijn wisselt vaak van kant, zodat oude "
        "support weerstand wordt. De laatste koers bepaalt aan welke kant een lijn ligt, "
        "dus een lijn kan van naam wisselen als de koers hem kruist.",
        "De lijnen beschrijven het verleden. Een koers kan terugveren van een lijn, er "
        "dwars doorheen lopen of hem negeren, en een lijn van één aanraking zegt weinig. "
        "Toppen die jonger zijn dan vijf dagen zijn nog niet bekend, dus de nieuwste keer "
        "ontbreekt. Hij voorspelt de toekomst niet.",
    ),
    Explanation(
        "pivots", "Pivot points",
        "Vijf koersniveaus voor de volgende handelsdag, uitgerekend uit de hoogste, de "
        "laagste en de slotkoers van de laatste opgeslagen dag. PP, de spil, is hun "
        "gemiddelde; R1 en R2 liggen erboven en S1 en S2 eronder.",
        "Gestippelde lijnen over de koersgrafiek, elk met zijn naam en koers: oranje voor "
        "R1 en R2, donkergrijs voor PP en groen voor S1 en S2. De lijnen horen bij de dag "
        "na de laatste op de grafiek en verschuiven als er een nieuwe dag wordt opgeslagen.",
        "Handelaren gebruiken ze als ruwe markeringen voor de dag: een koers boven PP geldt "
        "als een sterkere dag en onder PP als een zwakkere, en R1, R2, S1 en S2 zijn plekken "
        "waar de koers kan haperen. De afstand tussen de lijnen volgt hoe ver de koers op de "
        "laatste dag bewoog.",
        "Het is alleen rekenwerk op één dag, dus een rustige of ongewone laatste dag geeft "
        "lijnen die slecht passen. Niets zorgt ervoor dat de koers ze respecteert, en ze "
        "voorspellen de toekomst niet.",
    ),
    Explanation(
        "fibonacci", "Fibonacci levels",
        "Drie lijnen die een grote stijging of daling in stukken knippen: de punten waar de "
        "koers 38,2%, 50% of 61,8% van de beweging heeft teruggegeven. Na een daling tellen "
        "de lijnen omhoog vanaf de laagste koers, na een stijging omlaag vanaf de hoogste.",
        "Streep-stippellijnen in paars over de koersgrafiek, elk met zijn percentage en "
        "koers. Ze worden getekend voor één beweging: de hoogste en de laagste koers van de "
        "laatste 120 dagen, of van twee dagen die je kiest met de knop naast het vakje.",
        "Als een koers na een grote beweging terugloopt, kijken sommige handelaren naar "
        "deze drie lijnen voor de plek waar hij kan stoppen. Kies de twee dagen rond een "
        "duidelijke top en een duidelijk dal om de lijnen te laten passen bij de beweging "
        "waar je naar kijkt. Een koers die voorbij de lijn van 61,8% gaat, geldt als een "
        "koers die het grootste deel van de beweging heeft teruggegeven.",
        "De getallen komen uit een gewoonte en niet uit een wet, en er zijn veel andere "
        "verhoudingen in gebruik. De beweging die je kiest bepaalt waar de lijnen liggen, "
        "dus twee mensen kunnen op dezelfde grafiek andere lijnen trekken. Hij voorspelt de "
        "toekomst niet.",
    ),
    Explanation(
        "divergence", "Divergence",
        "Markeert de plekken waar de koers en de RSI het oneens zijn. De koers zakt naar een "
        "nieuw dieptepunt maar de RSI niet, of de koers klimt naar een nieuw hoogtepunt maar "
        "de RSI niet. De beweging heeft misschien geen kracht meer.",
        "Twee keerpunten van de koers, een paar dagen uit elkaar, worden vergeleken met de "
        "RSI op dezelfde dagen. Een gestippelde groene lijn onder de koers, met de woorden "
        "Bullish divergence, verbindt twee dieptepunten waarbij de koers lager werd en de RSI "
        "hoger. Een gestippelde oranje lijn boven de koers, met Bearish divergence, verbindt "
        "twee hoogtepunten waarbij de koers hoger werd en de RSI lager. Het getal ernaast is "
        "hoeveel dagen de twee keerpunten ten hoogste uit elkaar mogen liggen.",
        "Een bullish markering zegt dat de daling kracht verliest, een bearish markering dat "
        "de stijging dat doet. Sommige beleggers zien het als een vroeg teken van een keer en "
        "wachten tot de koers zelf draait voordat ze handelen. De regel boven de grafiek geeft "
        "de koers en de RSI van beide keerpunten. De RSI wordt berekend met het aantal dagen "
        "dat voor de RSI is ingesteld, ook als het paneel verborgen is.",
        "Het is een aanwijzing, geen belofte: in een sterke trend kan de koers nog lang doorgaan "
        "na een markering. Een keerpunt is pas een paar dagen later bekend, dus de nieuwste "
        "dagen tonen er nooit een. Hij voorspelt de toekomst niet.",
    ),
    Explanation(
        "sar", "Parabolic SAR",
        "Stippen die de koers volgen. Stippen onder de kaarsen betekenen dat de koers "
        "steeg; stippen erboven dat hij daalde. Een grotere ruit markeert de dag dat de "
        "stippen naar de andere kant springen.",
        "Een rij stippen op de koersgrafiek, een per dag. Bij een stijgende koers staan "
        "de stippen onder de kaarsen en kruipen ze omhoog; bij een dalende koers staan ze "
        "erboven en kruipen ze omlaag. Ze gaan sneller naarmate de trend langer duurt. "
        "Raakt de koers een stip, dan springen de stippen naar de andere kant van de koers "
        "en markeert een grotere ruit die dag.",
        "Stippen onder de koers: de trend is omhoog. Stippen erboven: de trend is omlaag. "
        "Sommige beleggers gebruiken de stip als niveau om te verkopen (een meelopende "
        "stop-loss), omdat hij met de koers meestijgt maar nooit terugzakt. De regel boven "
        "de grafiek geeft de koers van de stip en voegt het woord flipped toe op de dag "
        "van een sprong. Het getal ernaast bepaalt hoe snel de stippen de koers volgen: "
        "een hoger getal volgt dichter en springt vaker om.",
        "Bij een koers die zijwaarts beweegt springen de stippen steeds heen en weer en "
        "betekenen ze weinig. Hij volgt de koers, dus hij komt te laat bij keerpunten. "
        "Hij voorspelt de toekomst niet.",
    ),
)

#: Words used in the explanations that need a plain definition: ``(term, meaning)``.
GLOSSARY: tuple[tuple[str, str], ...] = (
    ("Slotkoers", "De prijs van de laatste transactie van een handelsdag."),
    ("Handelsdag", "Een dag dat de beurs open is; weekenden en feestdagen tellen niet mee."),
    ("Gemiddelde", "Tel de prijzen op en deel door hoeveel het er zijn."),
    ("Trend", "De richting waarin de koers zich in het algemeen beweegt: omhoog, omlaag "
              "of zijwaarts."),
    ("Overgekocht", "De koers is snel gestegen, en sommige beleggers verwachten dat hij "
                    "even stopt of daalt."),
    ("Oververkocht", "De koers is snel gedaald, en sommige beleggers verwachten dat hij "
                     "terugveert."),
    ("Divergence", "De koers en de RSI bewegen in verschillende richtingen: de een maakt een "
                   "nieuw dieptepunt of hoogtepunt en de ander niet."),
)

#: Shown at the end of the guide.
REMINDER = (
    "Een indicator vat koersen uit het verleden samen. Hij voorspelt de toekomst niet en "
    "is geen advies om te kopen of te verkopen."
)

#: The fixed words of the guide window.
LABELS = GuideLabels(
    window_title="Indicatorgids",
    heading="Indicatoren in gewone woorden",
    shows="Wat hij laat zien.",
    reading="Hoe je hem leest.",
    caution="Houd in gedachten.",
    words="Woorden die hierboven staan",
    language="Taal",
    close="Sluiten",
)

#: Tooltips of the controls that are not an indicator themselves (see
#: :data:`aexapp.explanations.CONTROL_TIPS`).
CONTROL_TIPS: dict[str, str] = {
    "overlay_button": "Kies welke voortschrijdende gemiddelden je ziet en hoeveel dagen "
                      "elk terugkijkt.",
    "band_button": "Kies hoeveel dagen de banden terugkijken en hoe breed ze zijn.",
    "macd_button": "Kies hoeveel dagen het snelle gemiddelde, het trage gemiddelde en de "
                   "signaallijn terugkijken.",
    "rsi_period": "Hoeveel dagen de RSI terugkijkt. 14 is de gebruikelijke keuze.",
    "sar_step": "Hoe snel de stippen van de Parabolic SAR de koers volgen. 0.02 is de "
                "gebruikelijke keuze; een hoger getal volgt dichter en springt vaker om.",
    "div_lookback": "Hoeveel dagen er ten hoogste tussen de twee keerpunten mogen liggen die "
                    "worden vergeleken. 20 is de gebruikelijke keuze; een hoger getal vindt "
                    "meer markeringen.",
    "atr_period": "Over hoeveel dagen de ATR middelt. 14 is de gebruikelijke keuze.",
    "adx_period": "Hoeveel dagen de ADX terugkijkt. 14 is de gebruikelijke keuze; een lager "
                  "getal reageert sneller en beweegt meer.",
    "keys_button": "De toetsen waarmee je de grafiek zonder muis zoomt en verschuift. F1 "
                   "toont ze ook.",
    "guide_button": "Een korte uitleg, in gewone woorden, van elke indicator op deze "
                    "grafiek.",
    "settings_button": "Vink op één scherm de indicatoren aan die elke grafiek moet "
                       "tonen.",
}
