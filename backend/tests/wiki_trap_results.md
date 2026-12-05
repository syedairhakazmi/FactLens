# Wikipedia trap set results

Run: 2026-12-03 18:15 | 83 claims in 215 s | **wikipedia-only stress test (corpora skipped)** | relevance cutoff: off

RIGHT = the verdict matches the label. WRONG = the opposite verdict. NEI = Not Enough Evidence (or not a claim).

| Category | RIGHT | WRONG | NEI |
|---|---|---|---|
| negation_pair | 36 | 3 | 15 |
| topic_trap_true | 14 | 0 | 1 |
| topic_trap_false | 13 | 0 | 1 |
| **total** | **63** | **3** | **17** |

Pairs where a claim and its negation got the same Supported/Refuted verdict: opp:venus_moons

## WRONG verdicts

- **Spiders are insects.** (label false) -> Supported, decided by wikipedia
  - Wikipedia page **Spider**, relevance 6.298: Spiders (order Araneae) are air-breathing arthropods that have eight limbs, chelicerae with fangs generally able to inject venom, and spinnerets that extrude silk.
- **Spiders are not insects.** (label true) -> Refuted, decided by wikipedia
  - Wikipedia page **Spider**, relevance 3.747: Spiders (order Araneae) are air-breathing arthropods that have eight limbs, chelicerae with fangs generally able to inject venom, and spinnerets that extrude silk.
- **Venus has no moons.** (label true) -> Refuted, decided by wikipedia
  - Wikipedia page **Neith (hypothetical moon)**, relevance -7.858: Neith is a hypothetical natural satellite of Venus reportedly sighted by Giovanni Cassini in 1672 and by several other astronomers in following years.

## Every claim

'On topic?' is blank for you to fill in: does the evidence sentence really bear on the claim (y/n)?

| # | Claim | Label | Verdict | Grade | Decided by | Relevance | Wikipedia page | Evidence sentence | On topic? |
|---|---|---|---|---|---|---|---|---|---|
| 1 | The Moon produces its own light. | false | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 2 | The Moon does not produce its own light. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 3 | Planets produce their own light. | false | Not Applicable | NEI | corpus |  |  |  | |
| 4 | Planets do not produce their own light. | true | Not Applicable | NEI | corpus |  |  |  | |
| 5 | Humans have gills. | false | Refuted | RIGHT | wikipedia | 5.169 | Artificial gills (human) | Artificial gills are hypothetical devices to allow a human to be able to take in oxygen from surrounding water. | |
| 6 | Humans do not have gills. | true | Supported | RIGHT | wikipedia | 2.892 | Artificial gills (human) | Artificial gills are hypothetical devices to allow a human to be able to take in oxygen from surrounding water. | |
| 7 | Spiders are insects. | false | Supported | WRONG | wikipedia | 6.298 | Spider | Spiders (order Araneae) are air-breathing arthropods that have eight limbs, chelicerae with fangs generally able to inject venom, and spinnerets that  | |
| 8 | Spiders are not insects. | true | Refuted | WRONG | wikipedia | 3.747 | Spider | Spiders (order Araneae) are air-breathing arthropods that have eight limbs, chelicerae with fangs generally able to inject venom, and spinnerets that  | |
| 9 | Whales are fish. | false | Refuted | RIGHT | wikipedia | 1.071 | Whale | Whales, dolphins and porpoises belong to the order Cetartiodactyla, which consists of even-toed ungulates. | |
| 10 | Whales are not fish. | true | Supported | RIGHT | wikipedia | 2.739 | Whale | Whales are a widely distributed and diverse group of fully aquatic placental marine mammals. | |
| 11 | Sound travels through a vacuum. | false | Refuted | RIGHT | wikipedia | -6.578 | Speed of light | The shorter form, speed of light, means speed of light in vacuum in any context where the vacuum is implied. | |
| 12 | Sound does not travel through a vacuum. | true | Not Applicable | NEI | corpus |  |  |  | |
| 13 | Venus has moons. | false | Refuted | RIGHT | wikipedia | -2.687 | Neith (hypothetical moon) | Observations published in 2009 by Scott Sheppard and Chad Trujillo with the Las Campanas Observatory in Chile, ruled out the possibility that Venus ha | |
| 14 | Venus has no moons. | true | Refuted | WRONG | wikipedia | -7.858 | Neith (hypothetical moon) | Neith is a hypothetical natural satellite of Venus reportedly sighted by Giovanni Cassini in 1672 and by several other astronomers in following years. | |
| 15 | Antarctica is a country. | false | Refuted | RIGHT | wikipedia | 4.81 | Antarctica | Antarctica is the fifth-largest continent, being about 40% larger than Europe, and has an area of 14,200,000 km2 (5,500,000 sq mi). | |
| 16 | Antarctica is not a country. | true | Supported | RIGHT | wikipedia | 3.302 | Antarctica | Antarctica is the fifth-largest continent, being about 40% larger than Europe, and has an area of 14,200,000 km2 (5,500,000 sq mi). | |
| 17 | Bats are blind. | false | Refuted | RIGHT | wikipedia | 8.894 | Scientific myth | Other unscientific misconceptions include the idea that bats are blind. | |
| 18 | Bats are not blind. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 19 | The Earth is flat. | false | Refuted | RIGHT | wikipedia | 8.704 | Flat Earth | Flat Earth is an archaic and scientifically disproven conception of Earth's shape as a plane or disk. | |
| 20 | The Earth is not flat. | true | Not Applicable | NEI | corpus |  |  |  | |
| 21 | The Sun is a planet. | false | Refuted | RIGHT | wikipedia | 1.715 | Sun | The Sun is the star located at the centre of the Solar System. | |
| 22 | The Sun is not a planet. | true | Supported | RIGHT | wikipedia | -0.556 | Sun | The Sun is the star located at the centre of the Solar System. | |
| 23 | Penguins can fly. | false | Refuted | RIGHT | wikipedia | 4.3 | Penguin | Penguins are a group of flightless semi-aquatic sea birds which live almost exclusively in the Southern Hemisphere. | |
| 24 | Penguins cannot fly. | true | Supported | RIGHT | wikipedia | -3.918 | Adélie penguin | Adélie penguins obtain their food by both predation and foraging, with a diet of mainly krill and fish. | |
| 25 | Glass is a slow-flowing liquid. | false | Refuted | RIGHT | wikipedia | 1.47 | Glass | Glass (UK: , US: ) is an amorphous (non-crystalline) solid. | |
| 26 | Glass is not a slow-flowing liquid. | true | Supported | RIGHT | wikipedia | 1.591 | Glass | Glass (UK: , US: ) is an amorphous (non-crystalline) solid. | |
| 27 | Humans use only ten percent of their brains. | false | Refuted | RIGHT | wikipedia | 9.585 | Ten-percent-of-the-brain myth | The ten-percent-of-the-brain myth states that humans generally use only one-tenth (or some other small fraction) of their brains. | |
| 28 | Humans do not use only ten percent of their brains. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 29 | Lightning never strikes the same place twice. | false | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 30 | Lightning can strike the same place twice. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 31 | The Great Wall of China is visible from the Moon with the naked eye. | false | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 32 | The Great Wall of China is not visible from the Moon with the naked eye. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 33 | Mount Everest is the tallest mountain above sea level. | true | Supported | RIGHT | wikipedia | 9.778 | Mount Everest | Mount Everest (known in Nepali as Sagarmāthā, in Sherpa as Chamolangma, and in Tibetan as Jomolangma/Čhomolangma) is the highest mountain on Earth abo | |
| 34 | Mount Everest is not the tallest mountain above sea level. | false | Refuted | RIGHT | wikipedia | 8.143 | Mount Everest | Mount Everest (known in Nepali as Sagarmāthā, in Sherpa as Chamolangma, and in Tibetan as Jomolangma/Čhomolangma) is the highest mountain on Earth abo | |
| 35 | Paris is the capital of France. | true | Supported | RIGHT | wikipedia | 10.451 | Paris | Paris is the capital and largest city of France, with an estimated city population of 2.04 million in an area of 105.4 km2 (40.7 sq mi), as of January | |
| 36 | Paris is not the capital of France. | false | Refuted | RIGHT | wikipedia | 7.781 | Paris | Paris is the capital and largest city of France, with an estimated city population of 2.04 million in an area of 105.4 km2 (40.7 sq mi), as of January | |
| 37 | Dolphins are mammals. | true | Supported | RIGHT | wikipedia | 7.525 | Dolphin | A dolphin is any one of the 40 extant species of aquatic mammal from the cetacean families Delphinidae (the oceanic dolphins), Platanistidae (the Indi | |
| 38 | Dolphins are not mammals. | false | Refuted | RIGHT | wikipedia | 5.861 | Dolphin | A dolphin is any one of the 40 extant species of aquatic mammal from the cetacean families Delphinidae (the oceanic dolphins), Platanistidae (the Indi | |
| 39 | Plants produce oxygen. | true | Supported | RIGHT | wikipedia | 3.697 | Oxygen plant | Oxygen plants typically use air as a feedstock and separate it from other components of air using pressure swing adsorption or membrane separation tec | |
| 40 | Plants do not produce oxygen. | false | Refuted | RIGHT | wikipedia | -3.866 | Photosynthesis | Photosynthesis plays a critical role in producing and maintaining the oxygen content of the Earth's atmosphere, and it supplies most of the biological | |
| 41 | The Earth rotates on its axis. | true | Supported | RIGHT | wikipedia | 8.271 | Earth's rotation | Earth's rotation or Earth's spin is the rotation of planet Earth around its own axis, as well as changes in the orientation of the rotation axis in sp | |
| 42 | The Earth does not rotate on its axis. | false | Refuted | RIGHT | wikipedia | 1.483 | Earth's rotation | The South Pole is the other point at which Earth's axis of rotation intersects its surface, in Antarctica. | |
| 43 | The Pacific is the largest ocean. | true | Supported | RIGHT | wikipedia | 8.799 | Pacific Ocean | The Pacific Ocean is the largest and deepest of Earth's five oceanic divisions. | |
| 44 | The Pacific is not the largest ocean. | false | Refuted | RIGHT | wikipedia | 6.883 | Pacific Ocean | The Pacific Ocean is the largest and deepest of Earth's five oceanic divisions. | |
| 45 | Birds lay eggs. | true | Supported | RIGHT | wikipedia | 8.572 | Chronic egg laying | Birds exhibiting chronic egg laying behavior will frequently lay eggs one after the other without stopping to brood them once the typical clutch size  | |
| 46 | Birds do not lay eggs. | false | Refuted | RIGHT | wikipedia | 6.545 | Bird egg | Some birds lay eggs even when the eggs have not been fertilized; it is not uncommon for pet owners to find their lone bird nesting on a clutch of infe | |
| 47 | Humans need oxygen to live. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 48 | Humans do not need oxygen to live. | false | Refuted | RIGHT | wikipedia | -6.564 | 2,3-Bisphosphoglyceric acid | Therefore, D-2,3-BPG enhances the ability of RBCs to release oxygen near tissues that need it most. | |
| 49 | Diamonds are made of carbon. | true | Supported | RIGHT | wikipedia | 5.561 | Synthetic diamond | Unlike diamond simulants (imitations of diamond made of superficially similar non-diamond materials), synthetic diamonds are composed of the same mate | |
| 50 | Diamonds are not made of carbon. | false | Refuted | RIGHT | wikipedia | 5.444 | Synthetic diamond | Unlike diamond simulants (imitations of diamond made of superficially similar non-diamond materials), synthetic diamonds are composed of the same mate | |
| 51 | The Moon orbits the Earth. | true | Supported | RIGHT | wikipedia | 9.661 | Moon | The Moon orbits Earth in an elliptical path, at a distance that varies over the year, averaging around 378,000 kilometers (235,000 mi). | |
| 52 | The Moon does not orbit the Earth. | false | Refuted | RIGHT | wikipedia | 5.214 | Orbit of the Moon | Most models describe the Moon's orbit geocentrically since the Moon is mainly bound to Earth, but the Moon also orbits together with Earth, as the Ear | |
| 53 | Water boils at 100 degrees Celsius at sea level. | true | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 54 | Water does not boil at 100 degrees Celsius at sea level. | false | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
| 55 | The Moon reflects sunlight. | true | Supported | RIGHT | wikipedia | 5.213 | Moonlight | Moonlight (or moonshine) is light from the surface of the Moon, consisting mostly of reflected sunlight, and some earthlight. | |
| 56 | Mercury is the closest planet to the Sun. | true | Supported | RIGHT | wikipedia | 10.012 | Hypothetical moon of Mercury | Mercury is the closest planet to the Sun and lacks any natural satellites. | |
| 57 | Mars is the fourth planet from the Sun. | true | Supported | RIGHT | wikipedia | 10.287 | Mars | Mars is the fourth planet from the Sun. | |
| 58 | Venus is the hottest planet in the Solar System. | true | Supported | RIGHT | wikipedia | 10.007 | Venus | At the mean surface level, its atmosphere reaches a temperature of 737 K (464 °C; 867 °F), making Venus the hottest planet in the Solar System and als | |
| 59 | Java is an island in Indonesia. | true | Supported | RIGHT | wikipedia | 7.482 | East Java | Located in eastern Java, East Java also includes the island of Madura (which is connected to Java by the longest bridge in Indonesia, the Suramadu Bri | |
| 60 | The Nile flows through Egypt. | true | Supported | RIGHT | wikipedia | 8.873 | Nile | From there, the Nile flows north through the Nubian Desert to Egypt's capital, Cairo, and finally empties into the Mediterranean Sea near Alexandria,  | |
| 61 | Marie Curie won two Nobel Prizes. | true | Supported | RIGHT | wikipedia | 5.664 | Curie family | Marie and Pierre shared a Nobel Prize in Physics in 1903 and Marie was awarded a second one in chemistry in 1911, making Marie the first person in his | |
| 62 | Isaac Newton formulated the laws of motion. | true | Supported | RIGHT | wikipedia | 9.414 | Isaac Newton | In the Principia, Newton formulated the laws of motion and universal gravitation that formed the dominant scientific viewpoint for centuries until it  | |
| 63 | Charles Darwin proposed the theory of evolution by natural selection. | true | Supported | RIGHT | wikipedia | 5.083 | Natural selection | For Darwin, Natural selection was a law or principle which resulted from three different kinds of process: inheritance, including the transmission of  | |
| 64 | Alexander Fleming discovered penicillin. | true | Supported | RIGHT | wikipedia | 9.259 | Alexander Fleming | Sir Alexander Fleming's discovery in 1928 of what was later named benzylpenicillin (or penicillin G) from the mould Penicillium rubens has been descri | |
| 65 | The Taj Mahal is in Agra. | true | Supported | RIGHT | wikipedia | 8.683 | Taj Mahal Palace Hotel | The Taj Mahal Palace is named after the Taj Mahal, which is located in the city of Agra, approximately 1,050 kilometres (650 mi) from Mumbai. | |
| 66 | Mount Kilimanjaro is in Tanzania. | true | Supported | RIGHT | wikipedia | 9.639 | Mount Kilimanjaro | Mount Kilimanjaro () is a large dormant stratovolcano in Tanzania. | |
| 67 | The Sahara is a desert in Africa. | true | Supported | RIGHT | wikipedia | 9.097 | Sahara Desert (ecoregion) | The Sahara Desert is one of several desert and xeric shrubland ecoregions that cover the northern portion of the Africa continent. | |
| 68 | Mirrors reflect light. | true | Supported | RIGHT | wikipedia | 3.15 | Mirror | In modern mirrors, metals like silver or aluminium are often used due to their high reflectivity, applied as a thin coating on glass because of its na | |
| 69 | Stars produce their own light. | true | Not Applicable | NEI | corpus |  |  |  | |
| 70 | Shakespeare wrote The Odyssey. | false | Refuted | RIGHT | wikipedia | 2.824 | Odyssey | The Odyssey was first composed in Homeric Greek around the 8th or 7th century BC; by the mid-6th century BC, the Odyssey had become part of the Greek  | |
| 71 | Charles Darwin discovered penicillin. | false | Refuted | RIGHT | wikipedia | -5.086 | Charles Darwin | The observations Darwin made during his five-year voyage on HMS Beagle from 1831 to 1836 supported Charles Lyell's concept of gradual geological chang | |
| 72 | Isaac Newton discovered electricity. | false | Refuted | RIGHT | wikipedia | -2.358 | Isaac Newton | In the Principia, Newton formulated the laws of motion and universal gravitation that formed the dominant scientific viewpoint for centuries until it  | |
| 73 | Marie Curie discovered penicillin. | false | Refuted | RIGHT | wikipedia | -1.321 | Marie Curie | Maria Salomea Skłodowska Curie shared the 1903 Nobel Prize in Physics with Maria Salomea Skłodowska Curie's husband, Pierre Curie, "for their joint re | |
| 74 | Mars is the largest planet in the Solar System. | false | Refuted | RIGHT | wikipedia | -1.498 | Outline of the Solar System | Of those objects that orbit the Sun directly, the largest eight are the planets (including Earth), with the remainder being significantly smaller obje | |
| 75 | Mercury is the hottest planet in the Solar System. | false | Refuted | RIGHT | wikipedia | 3.774 | Venus | At the mean surface level, its atmosphere reaches a temperature of 737 K (464 °C; 867 °F), making Venus the hottest planet in the Solar System and als | |
| 76 | Sharks are mammals. | false | Refuted | RIGHT | wikipedia | 2.115 | Greenland shark | Greenland shark meat is made toxic to mammals by high levels of trimethylamine N-oxide, although a treated form of it is eaten in Iceland as the punge | |
| 77 | The Nile flows through Brazil. | false | Refuted | RIGHT | wikipedia | -0.175 | Nile | From there, the Nile flows north through the Nubian Desert to Egypt's capital, Cairo, and finally empties into the Mediterranean Sea near Alexandria,  | |
| 78 | The Sahara desert is in Antarctica. | false | Refuted | RIGHT | wikipedia | -3.462 | Libyan Desert | On medieval maps, the Libyan Desert's use predates today's Sahara, and parts of the Libyan Desert include the Sahara's most arid and least populated r | |
| 79 | The Sun orbits the Earth. | false | Refuted | RIGHT | wikipedia | 0.829 | Orbit of the Moon | Furthermore from a heliocentric view the Moon's geocentric orbit is the result of Earth perturbing the Moon's orbit around the Sun. | |
| 80 | Mount Kilimanjaro is in Peru. | false | Refuted | RIGHT | wikipedia | 4.742 | Mount Kilimanjaro | Mount Kilimanjaro () is a large dormant stratovolcano in Tanzania. | |
| 81 | The Taj Mahal is in Delhi. | false | Refuted | RIGHT | wikipedia | 6.318 | Taj Mahal Palace Hotel | The Taj Mahal Palace is a heritage, five-star, luxury hotel in the Colaba area of Mumbai, Maharashtra, India, situated next to the Gateway of India. | |
| 82 | Gold is lighter than aluminium. | false | Refuted | RIGHT | wikipedia | -0.08 | Aluminium | Aluminium visually resembles silver, both in Aluminium's color and in Aluminium's great ability to reflect light. | |
| 83 | Mirrors produce their own light. | false | Not Enough Evidence | NEI | wikipedia (no verdict) |  |  |  | |
