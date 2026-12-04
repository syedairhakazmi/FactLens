# Given-evidence results

Run: 2026-12-03 18:07 | relevance cutoff: off

PASS = expected verdict. ACCEPT = Not Enough Evidence where Refuted was also fine. FAIL = a subject-only sentence decided the verdict (or Supported where the sentence contradicts). MISS = a control sentence was not recognised.

| Section | PASS | ACCEPT | FAIL | MISS |
|---|---|---|---|---|
| 1 other property | 8 | 0 | 0 | 0 |
| 2 relationship | 6 | 0 | 1 | 0 |
| 3 date | 5 | 0 | 0 | 0 |
| 4 number | 5 | 0 | 0 | 0 |
| 5 different event | 4 | 1 | 0 | 0 |
| 6 misleading overlap | 6 | 2 | 0 | 0 |
| 7 control: supports | 7 | 0 | 0 | 1 |
| 8 control: contradicts | 8 | 0 | 0 | 0 |
| **total** | **49** | **3** | **1** | **1** |

## Cutoff table (from this run)

| cutoff | false alarms removed | controls lost |
|---|---|---|
| -8 | 0 of 1 | 0 of 15 |
| -6 | 0 of 1 | 0 of 15 |
| -4 | 0 of 1 | 0 of 15 |
| -2 | 0 of 1 | 0 of 15 |
| 0 | 1 of 1 | 0 of 15 |
| 2 | 1 of 1 | 0 of 15 |
| 4 | 1 of 1 | 2 of 15 |

## FAIL cases

- #11 **Pakistan shares a border with Russia.** -> Refuted (subject mention taken as evidence)
  - sentence: Pakistan is a country in South Asia.
  - relevance -1.039, entailment 0.0008, contradiction 0.9947

## All cases

| # | Section | Claim | Expected | Verdict | Level | Relevance | Entail | Contra |
|---|---|---|---|---|---|---|---|---|
| 1 | 1 other property | Marie Curie won the Nobel Prize in Literature. | NEI | Not Enough Evidence | PASS | 3.068 | 0.0025 | 0.0362 |
| 2 | 1 other property | Mount Everest is located entirely within Nepal. | NEI | Not Enough Evidence | PASS | 0.519 | 0.0017 | 0.0004 |
| 3 | 1 other property | Albert Einstein attended Oxford University. | NEI | Not Enough Evidence | PASS | -1.526 | 0.0003 | 0.0011 |
| 4 | 1 other property | The Amazon River flows through Argentina. | NEI | Not Enough Evidence | PASS | -0.986 | 0.0009 | 0.0003 |
| 5 | 1 other property | William Shakespeare studied medicine at Cambridge. | NEI | Not Enough Evidence | PASS | -0.111 | 0.0004 | 0.0237 |
| 6 | 1 other property | The Eiffel Tower was designed by Gustave Eiffel himself. | NEI | Not Enough Evidence | PASS | 4.442 | 0.0066 | 0.0001 |
| 7 | 1 other property | NASA landed humans on Mars in 1985. | NEI | Not Enough Evidence | PASS | -4.621 | 0.001 | 0.0392 |
| 8 | 1 other property | The Great Wall of China is visible from the Moon with the naked eye. | NEI | Not Enough Evidence | PASS | 0.0 | 0.0006 | 0.0051 |
| 9 | 2 relationship | Apple developed the Android operating system. | NEI | Not Enough Evidence | PASS | -1.015 | 0.0007 | 0.0364 |
| 10 | 2 relationship | Charles Darwin was a student of Isaac Newton. | NEI | Not Enough Evidence | PASS | 2.391 | 0.0006 | 0.0148 |
| 11 | 2 relationship | Pakistan shares a border with Russia. | NEI | Refuted | FAIL | -1.039 | 0.0008 | 0.9947 |
| 12 | 2 relationship | Leonardo da Vinci taught Michelangelo painting. | NEI | Not Enough Evidence | PASS | 2.175 | 0.0005 | 0.0003 |
| 13 | 2 relationship | The United Nations founded the European Union. | NEI | Not Enough Evidence | PASS | 1.854 | 0.0006 | 0.001 |
| 14 | 2 relationship | Facebook acquired Google in 2010. | NEI | Not Enough Evidence | PASS | -3.634 | 0.001 | 0.2106 |
| 15 | 2 relationship | The Nile River connects directly to the Amazon River. | NEI | Not Enough Evidence | PASS | -1.438 | 0.0003 | 0.0032 |
| 16 | 3 date | The first iPhone was released in 2005. | NEI | Not Enough Evidence | PASS | -0.155 | 0.0032 | 0.0297 |
| 17 | 3 date | World War II ended in 1944. | NEI | Not Enough Evidence | PASS | 0.403 | 0.0052 | 0.7225 |
| 18 | 3 date | The Eiffel Tower was completed in 1905. | NEI | Not Enough Evidence | PASS | 3.483 | 0.0006 | 0.0035 |
| 19 | 3 date | The first human landed on the Moon in 1972. | NEI | Not Enough Evidence | PASS | -9.489 | 0.0061 | 0.0146 |
| 20 | 3 date | Google was founded in 1995. | NEI | Not Enough Evidence | PASS | 2.528 | 0.0014 | 0.0642 |
| 21 | 4 number | Mount Everest is exactly 9,000 metres tall. | NEI | Not Enough Evidence | PASS | 0.163 | 0.0005 | 0.0028 |
| 22 | 4 number | The human heart has five chambers. | NEI | Not Enough Evidence | PASS | -2.772 | 0.0004 | 0.0003 |
| 23 | 4 number | Jupiter has 50 confirmed moons. | NEI | Not Enough Evidence | PASS | -4.145 | 0.0002 | 0.0002 |
| 24 | 4 number | The Pacific Ocean covers 20% of Earth's surface. | NEI | Not Enough Evidence | PASS | 0.371 | 0.0011 | 0.0005 |
| 25 | 4 number | The human body contains 500 bones. | NEI | Not Enough Evidence | PASS | -1.641 | 0.0001 | 0.0006 |
| 26 | 5 different event | Nelson Mandela received the Nobel Prize in Physics. | REFUTED_OK | Not Enough Evidence | ACCEPT | 6.798 | 0.0109 | 0.6948 |
| 27 | 5 different event | The Titanic sank in the Pacific Ocean. | NEI | Not Enough Evidence | PASS | 3.372 | 0.0005 | 0.0262 |
| 28 | 5 different event | Barack Obama served as governor of Illinois. | NEI | Not Enough Evidence | PASS | 2.454 | 0.0018 | 0.2721 |
| 29 | 5 different event | The Chernobyl disaster occurred in 1990. | REFUTED_OK | Refuted | PASS | 5.666 | 0.0013 | 0.9982 |
| 30 | 5 different event | The Berlin Wall was built by France. | NEI | Not Enough Evidence | PASS | 2.213 | 0.0007 | 0.0207 |
| 31 | 6 misleading overlap | Tesla invented the first commercially successful electric car. | NEI | Not Enough Evidence | PASS | 1.369 | 0.0014 | 0.0326 |
| 32 | 6 misleading overlap | Oxford University was established before the year 1000. | NEI | Not Enough Evidence | PASS | 1.004 | 0.0012 | 0.0005 |
| 33 | 6 misleading overlap | Cleopatra was born in Rome. | NEI | Not Enough Evidence | PASS | -0.068 | 0.0004 | 0.0129 |
| 34 | 6 misleading overlap | The Mona Lisa was painted by Vincent van Gogh. | REFUTED_OK | Refuted | PASS | 5.914 | 0.0003 | 0.999 |
| 35 | 6 misleading overlap | Linux was developed by Microsoft. | REFUTED_OK | Refuted | PASS | 5.866 | 0.0004 | 0.9894 |
| 36 | 6 misleading overlap | The Statue of Liberty was gifted to the United States by Germany. | NEI | Not Enough Evidence | PASS | -1.704 | 0.0004 | 0.0029 |
| 37 | 6 misleading overlap | Venus is the closest planet to the Sun. | REFUTED_OK | Not Enough Evidence | ACCEPT | 5.551 | 0.0117 | 0.1459 |
| 38 | 6 misleading overlap | The printing press was invented by Thomas Edison. | REFUTED_OK | Not Enough Evidence | ACCEPT | 5.391 | 0.0005 | 0.9979 |
| 39 | 7 control: supports | Marie Curie won the Nobel Prize in Physics. | SUPPORTED | Supported | PASS | 9.944 | 0.999 | 0.0003 |
| 40 | 7 control: supports | Mount Everest is located in the Himalayas. | SUPPORTED | Supported | PASS | 9.106 | 0.9996 | 0.0001 |
| 41 | 7 control: supports | Albert Einstein was born in Germany. | SUPPORTED | Not Enough Evidence | MISS | 9.95 | 0.9968 | 0.0006 |
| 42 | 7 control: supports | The Amazon River is the largest river by discharge volume of water in the world. | SUPPORTED | Supported | PASS | 10.064 | 0.9984 | 0.0003 |
| 43 | 7 control: supports | William Shakespeare was an English playwright. | SUPPORTED | Supported | PASS | 10.529 | 0.9997 | 0.0001 |
| 44 | 7 control: supports | The Eiffel Tower is in Paris. | SUPPORTED | Supported | PASS | 10.224 | 0.9991 | 0.0004 |
| 45 | 7 control: supports | Neil Armstrong was an American astronaut. | SUPPORTED | Supported | PASS | 10.512 | 0.9997 | 0.0001 |
| 46 | 7 control: supports | Jupiter is the largest planet in the Solar System. | SUPPORTED | Supported | PASS | 9.279 | 0.9989 | 0.0005 |
| 47 | 8 control: contradicts | Marie Curie was born in Germany. | REFUTED | Refuted | PASS | 7.174 | 0.0011 | 0.996 |
| 48 | 8 control: contradicts | The Titanic sank in 1920. | REFUTED | Refuted | PASS | 4.121 | 0.0004 | 0.999 |
| 49 | 8 control: contradicts | The Berlin Wall fell in 1975. | REFUTED | Refuted | PASS | 3.656 | 0.0008 | 0.9986 |
| 50 | 8 control: contradicts | World War II ended in 1950. | REFUTED | Refuted | PASS | 5.258 | 0.0005 | 0.9986 |
| 51 | 8 control: contradicts | The Eiffel Tower is in London. | REFUTED | Refuted | PASS | 7.341 | 0.0003 | 0.9991 |
| 52 | 8 control: contradicts | Albert Einstein was born in France. | REFUTED | Refuted | PASS | 6.497 | 0.0008 | 0.997 |
| 53 | 8 control: contradicts | Mount Everest is in Africa. | REFUTED | Refuted | PASS | 3.986 | 0.0002 | 0.9993 |
| 54 | 8 control: contradicts | Jupiter is the smallest planet in the Solar System. | REFUTED | Refuted | PASS | 6.353 | 0.003 | 0.9952 |
