# Listivaate kirjekaart

Kõik moodulite listivaated ja Kinnistu mooduli seoste puu näitavad sama kaarti: `ModuleCardFactory.create_item_card`
teeb `widgets/RecordCard/record_card.py` kaardi. Kujunduse valis kasutaja 29.11.2026.

## Ülesehitus

| Osa | Fail |
|---|---|
| Kaart: osad, paigutus, värvide jagamine | `record_card.py` |
| Laiuse reeglid | `rules.py` |
| Värvid staatuse ja teema järgi | `tones.py` |
| Päise kuma ja joon | `header_band.py` |
| Number ja staatus (klõps avab staatuste menüü) | `status_block.py` |
| Tähtaeg või algus; hiirega teised kuupäevad | `date_block.py` |
| Kaherealine nimi, initsiaalid, loendurid | `parts.py` |

All real on tüüp, tunnused, „Rohkem“ (`ExtraInfoFrame.handle`) ja nupud
(`ModuleConnectionActions`).

## Laius

Klassi määrab **kaardi** laius. Number, staatus ja nimi on näha alati.

| | L (alates 900) | M (640–899) | S (460–639) | XS (alla 460) |
|---|---|---|---|---|
| Nimi | 1 rida | 1 rida | kuni 2 rida | kuni 2 rida |
| Klient | nime järel | nime all | nime all | peidus |
| Kuupäev | päises | päises | päises, lühike | nime all, lühike |
| Vastutaja | päises | päises | all real | peidus |
| Kontaktid | plaadid | plaadid | initsiaalid | arv |
| Tunnused | grupid | grupid | grupid | arv |
| Tüüp | all real | all real | nime vihjes | nime vihjes |
| Nupud | ikoon ja sõna | ikoonid | ikoonid | üks menüünupp |
| Numbriplokk | täis | täis | tihedam | tihedam |

Laiemaks minnes peab piir ületatama 20 px võrra, et paigutus piiri peal ei vilguks.
Uue osa lisamisel kontrolli, et kaardi `minimumSizeHint` mahub igas klassis klassi
kitsaimasse laiusse (`tests/test_record_card.py`).

## Reeglid muutmisel

- Osad tehakse kaardi loomisel üks kord; laiuse muutus tõstab neid ringi.
- Iga värv tuleb `Tones`-ist; `apply_status` ja `retheme` värvivad kaardi uuesti.
- Kaardil on oma vari (`QGraphicsDropShadowEffect`); selle sisse teist graafikaefekti
  ei lisata.

## Loendi tööriistariba ja grupi päised

Tööriistariba (`ui/ToolbarArea.py`) kasutab sama nelja laiusklassi; klassi määrab riba
laius. Mõõdud on failis `ui/toolbar_layouts.py`.

| | L | M | S | XS |
|---|---|---|---|---|
| Filtrid | üksteise all | üksteise all, kitsamad | kõrvuti | „Filtrid“ nupu all |
| Sordi ja grupeeri | üksteise all | üksteise all | üksteise all | üks „Vaade“ nupp |
| Näidikud | samas reas | samas reas | eraldi real | eraldi real |
| Graafik | kuni 260 | kuni 180 | kuni 200 | peidus |
| Mooduli nupp | tekstiga | „+“ | „+“ | „+“ |

Grupi päis (`ui/group_header.py`) on grupi värvis sakk joonel: staatusel staatuse värv,
tähtaja grupil punane või kollane, vastutajal initsiaalid, prioriteedil lipp. Keritud
grupi päis jääb loendi ülaossa.
