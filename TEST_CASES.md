# FactLens manual test suite - 1,000 cases

Generated 2026-12-05. Every row is one input to paste into the app; the expected column describes the claim-handling behavior that the pipeline should show.

How to read the expected column:

- **Fact rows** assert that the claim is checkable. The verdict itself (Supported / Refuted / Not Enough Evidence) is decided by the retrieved evidence, so it is not fixed in this sheet.
- **Urdu rows** are translated to English first; the expected behavior describes the translated sentence.
- **Roman Urdu** is not detected by script, so it takes the English path today. Those rows are marked as a known gap.
- **Duplicate rows** rely on the fact key: articles and copulas (is/are/was/were/be/been) are ignored, so a tense-only repeat mirrors the first verdict.
- **Tense rows** explain a past-tense claim against present evidence with a TENSE SIGNAL note. The note never changes the verdict. Detection uses is/are/am vs was/were only.
- **Probe rows** are robustness observations rather than strict pass/fail checks.

## Case counts

| Section | Cases |
|---|---|
| English opinions | 80 |
| English subjective comments | 30 |
| English hedged facts | 70 |
| English hedged opinions | 40 |
| English facts | 80 |
| English questions | 60 |
| Number claims | 50 |
| Negated claims | 50 |
| Tense claims | 50 |
| Wrong named entities | 40 |
| Duplicate facts | 40 |
| Long English paragraphs | 30 |
| Urdu facts | 80 |
| Urdu opinions | 40 |
| Urdu questions | 30 |
| Urdu numbers | 30 |
| Roman Urdu | 40 |
| Mixed Urdu-English | 40 |
| Edge cases | 50 |
| Long Urdu paragraphs | 20 |
| Attribution and rumor | 30 |
| Script and Unicode edges | 20 |
| **Total** | **1000** |

---

## English opinions (80 cases)

| ID | Input | Expected |
|---|---|---|
| T-001 | The new policy is terrible. | Not checkable; Opinion (skipped) |
| T-002 | Honestly, The new policy is terrible. | Not checkable; Opinion (skipped) |
| T-003 | This restaurant is the best in the city. | Not checkable; Opinion (skipped) |
| T-004 | Honestly, This restaurant is the best in the city. | Not checkable; Opinion (skipped) |
| T-005 | The movie was boring. | Not checkable; Opinion (skipped) |
| T-006 | Honestly, The movie was boring. | Not checkable; Opinion (skipped) |
| T-007 | Her latest novel is a masterpiece. | Not checkable; Opinion (skipped) |
| T-008 | Honestly, Her latest novel is a masterpiece. | Not checkable; Opinion (skipped) |
| T-009 | The weather today is lovely. | Not checkable; Opinion (skipped) |
| T-010 | Honestly, The weather today is lovely. | Not checkable; Opinion (skipped) |
| T-011 | The traffic in Lahore is unbearable. | Not checkable; Opinion (skipped) |
| T-012 | Honestly, The traffic in Lahore is unbearable. | Not checkable; Opinion (skipped) |
| T-013 | This phone is overrated. | Not checkable; Opinion (skipped) |
| T-014 | Honestly, This phone is overrated. | Not checkable; Opinion (skipped) |
| T-015 | The final exam was unfair. | Not checkable; Opinion (skipped) |
| T-016 | Honestly, The final exam was unfair. | Not checkable; Opinion (skipped) |
| T-017 | The hotel room is disgusting. | Not checkable; Opinion (skipped) |
| T-018 | Honestly, The hotel room is disgusting. | Not checkable; Opinion (skipped) |
| T-019 | His speech was inspiring. | Not checkable; Opinion (skipped) |
| T-020 | Honestly, His speech was inspiring. | Not checkable; Opinion (skipped) |
| T-021 | The cricket match was thrilling. | Not checkable; Opinion (skipped) |
| T-022 | Honestly, The cricket match was thrilling. | Not checkable; Opinion (skipped) |
| T-023 | The service at the bank is awful. | Not checkable; Opinion (skipped) |
| T-024 | Honestly, The service at the bank is awful. | Not checkable; Opinion (skipped) |
| T-025 | The museum is fascinating. | Not checkable; Opinion (skipped) |
| T-026 | Honestly, The museum is fascinating. | Not checkable; Opinion (skipped) |
| T-027 | The metro station is ugly. | Not checkable; Opinion (skipped) |
| T-028 | Honestly, The metro station is ugly. | Not checkable; Opinion (skipped) |
| T-029 | This laptop is a waste of money. | Not checkable; Opinion (skipped) |
| T-030 | Honestly, This laptop is a waste of money. | Not checkable; Opinion (skipped) |
| T-031 | The wedding was beautiful. | Not checkable; Opinion (skipped) |
| T-032 | Honestly, The wedding was beautiful. | Not checkable; Opinion (skipped) |
| T-033 | The presentation was dull. | Not checkable; Opinion (skipped) |
| T-034 | Honestly, The presentation was dull. | Not checkable; Opinion (skipped) |
| T-035 | The new curriculum is confusing. | Not checkable; Opinion (skipped) |
| T-036 | Honestly, The new curriculum is confusing. | Not checkable; Opinion (skipped) |
| T-037 | The website looks outdated. | Not checkable; Opinion (skipped) |
| T-038 | Honestly, The website looks outdated. | Not checkable; Opinion (skipped) |
| T-039 | The hospital food tastes horrible. | Not checkable; Opinion (skipped) |
| T-040 | Honestly, The hospital food tastes horrible. | Not checkable; Opinion (skipped) |
| T-041 | This woman is evil. | Not checkable; Opinion (skipped) |
| T-042 | Honestly, This woman is evil. | Not checkable; Opinion (skipped) |
| T-043 | He is a good boy. | Not checkable; Opinion (skipped) |
| T-044 | Honestly, He is a good boy. | Not checkable; Opinion (skipped) |
| T-045 | That movie is wonderful. | Not checkable; Opinion (skipped) |
| T-046 | Honestly, That movie is wonderful. | Not checkable; Opinion (skipped) |
| T-047 | The ending was disappointing. | Not checkable; Opinion (skipped) |
| T-048 | Honestly, The ending was disappointing. | Not checkable; Opinion (skipped) |
| T-049 | This design is brilliant. | Not checkable; Opinion (skipped) |
| T-050 | Honestly, This design is brilliant. | Not checkable; Opinion (skipped) |
| T-051 | Their customer support is useless. | Not checkable; Opinion (skipped) |
| T-052 | Honestly, Their customer support is useless. | Not checkable; Opinion (skipped) |
| T-053 | The lecture was boring. | Not checkable; Opinion (skipped) |
| T-054 | Honestly, The lecture was boring. | Not checkable; Opinion (skipped) |
| T-055 | This shirt is ugly. | Not checkable; Opinion (skipped) |
| T-056 | Honestly, This shirt is ugly. | Not checkable; Opinion (skipped) |
| T-057 | The hotel is amazing. | Not checkable; Opinion (skipped) |
| T-058 | Honestly, The hotel is amazing. | Not checkable; Opinion (skipped) |
| T-059 | The food here is delicious. | Not checkable; Opinion (skipped) |
| T-060 | Honestly, The food here is delicious. | Not checkable; Opinion (skipped) |
| T-061 | This book is overrated. | Not checkable; Opinion (skipped) |
| T-062 | Honestly, This book is overrated. | Not checkable; Opinion (skipped) |
| T-063 | The concert was fantastic. | Not checkable; Opinion (skipped) |
| T-064 | Honestly, The concert was fantastic. | Not checkable; Opinion (skipped) |
| T-065 | The app is frustrating. | Not checkable; Opinion (skipped) |
| T-066 | Honestly, The app is frustrating. | Not checkable; Opinion (skipped) |
| T-067 | His performance was mediocre. | Not checkable; Opinion (skipped) |
| T-068 | Honestly, His performance was mediocre. | Not checkable; Opinion (skipped) |
| T-069 | The new manager is incompetent. | Not checkable; Opinion (skipped) |
| T-070 | Honestly, The new manager is incompetent. | Not checkable; Opinion (skipped) |
| T-071 | The park is beautiful. | Not checkable; Opinion (skipped) |
| T-072 | Honestly, The park is beautiful. | Not checkable; Opinion (skipped) |
| T-073 | The exam paper was too hard. | Not checkable; Opinion (skipped) |
| T-074 | Honestly, The exam paper was too hard. | Not checkable; Opinion (skipped) |
| T-075 | This game is addictive. | Not checkable; Opinion (skipped) |
| T-076 | Honestly, This game is addictive. | Not checkable; Opinion (skipped) |
| T-077 | The ending of the series was terrible. | Not checkable; Opinion (skipped) |
| T-078 | Honestly, The ending of the series was terrible. | Not checkable; Opinion (skipped) |
| T-079 | The proposal is ridiculous. | Not checkable; Opinion (skipped) |
| T-080 | Honestly, The proposal is ridiculous. | Not checkable; Opinion (skipped) |

## English subjective comments (30 cases)

| ID | Input | Expected |
|---|---|---|
| T-081 | This garden looks wonderful. | Not checkable; Opinion (skipped) |
| T-082 | That idea sounds ridiculous. | Not checkable; Opinion (skipped) |
| T-083 | The soup tastes awful. | Not checkable; Opinion (skipped) |
| T-084 | The mattress feels uncomfortable. | Not checkable; Opinion (skipped) |
| T-085 | Her voice sounds lovely. | Not checkable; Opinion (skipped) |
| T-086 | The plan seems risky. | Not checkable; Opinion (skipped) |
| T-087 | The room smells terrible. | Not checkable; Opinion (skipped) |
| T-088 | That excuse sounds pathetic. | Not checkable; Opinion (skipped) |
| T-089 | The city looks beautiful at night. | Not checkable; Opinion (skipped) |
| T-090 | His argument seems weak. | Not checkable; Opinion (skipped) |
| T-091 | The new logo looks cheap. | Not checkable; Opinion (skipped) |
| T-092 | The coffee tastes bitter. | Not checkable; Opinion (skipped) |
| T-093 | The fabric feels rough. | Not checkable; Opinion (skipped) |
| T-094 | The ending seems rushed. | Not checkable; Opinion (skipped) |
| T-095 | The joke sounds offensive. | Not checkable; Opinion (skipped) |
| T-096 | This chair feels flimsy. | Not checkable; Opinion (skipped) |
| T-097 | The music sounds repetitive. | Not checkable; Opinion (skipped) |
| T-098 | The results seem disappointing. | Not checkable; Opinion (skipped) |
| T-099 | The road looks dangerous. | Not checkable; Opinion (skipped) |
| T-100 | The story sounds implausible. | Not checkable; Opinion (skipped) |
| T-101 | What a great victory for the team! | Not checkable; Opinion (skipped) |
| T-102 | What an awful decision by the board! | Not checkable; Opinion (skipped) |
| T-103 | How wonderful this garden looks! | Not checkable; Opinion (skipped) |
| T-104 | How terrible that accident was! | Not checkable; Opinion (skipped) |
| T-105 | What a brilliant catch! | Not checkable; Opinion (skipped) |
| T-106 | What a boring film! | Not checkable; Opinion (skipped) |
| T-107 | How ridiculous this rule is! | Not checkable; Opinion (skipped) |
| T-108 | What an inspiring speech! | Not checkable; Opinion (skipped) |
| T-109 | How delicious this biryani tastes! | Not checkable; Opinion (skipped) |
| T-110 | What a disappointing result! | Not checkable; Opinion (skipped) |

## English hedged facts (70 cases)

| ID | Input | Expected |
|---|---|---|
| T-111 | I think the capital of France is Paris. | Hedge removed; the remaining fact is checked |
| T-112 | In my opinion, the capital of France is Paris. | Hedge removed; the remaining fact is checked |
| T-113 | I believe water boils at 100 degrees Celsius. | Hedge removed; the remaining fact is checked |
| T-114 | I feel water boils at 100 degrees Celsius. | Hedge removed; the remaining fact is checked |
| T-115 | In my opinion, the Earth orbits the Sun. | Hedge removed; the remaining fact is checked |
| T-116 | I reckon the Earth orbits the Sun. | Hedge removed; the remaining fact is checked |
| T-117 | I feel Pakistan won the 1992 Cricket World Cup. | Hedge removed; the remaining fact is checked |
| T-118 | I think Pakistan won the 1992 Cricket World Cup. | Hedge removed; the remaining fact is checked |
| T-119 | I reckon the Nile flows through Egypt. | Hedge removed; the remaining fact is checked |
| T-120 | I believe the Nile flows through Egypt. | Hedge removed; the remaining fact is checked |
| T-121 | I think Mount Everest is the highest mountain in the world. | Hedge removed; the remaining fact is checked |
| T-122 | In my opinion, Mount Everest is the highest mountain in the world. | Hedge removed; the remaining fact is checked |
| T-123 | I believe the human body has 206 bones. | Hedge removed; the remaining fact is checked |
| T-124 | I feel the human body has 206 bones. | Hedge removed; the remaining fact is checked |
| T-125 | In my opinion, Tokyo is the capital of Japan. | Hedge removed; the remaining fact is checked |
| T-126 | I reckon Tokyo is the capital of Japan. | Hedge removed; the remaining fact is checked |
| T-127 | I feel the Pacific is the largest ocean. | Hedge removed; the remaining fact is checked |
| T-128 | I think the Pacific is the largest ocean. | Hedge removed; the remaining fact is checked |
| T-129 | I reckon the speed of light is about 300,000 kilometres per second. | Hedge removed; the remaining fact is checked |
| T-130 | I believe the speed of light is about 300,000 kilometres per second. | Hedge removed; the remaining fact is checked |
| T-131 | I think Islamabad became the capital of Pakistan in 1960. | Hedge removed; the remaining fact is checked |
| T-132 | In my opinion, Islamabad became the capital of Pakistan in 1960. | Hedge removed; the remaining fact is checked |
| T-133 | I believe the Great Wall is in China. | Hedge removed; the remaining fact is checked |
| T-134 | I feel the Great Wall is in China. | Hedge removed; the remaining fact is checked |
| T-135 | In my opinion, COVID-19 was declared a pandemic in 2020. | Hedge removed; the remaining fact is checked |
| T-136 | I reckon COVID-19 was declared a pandemic in 2020. | Hedge removed; the remaining fact is checked |
| T-137 | I feel the Battle of Waterloo was fought in 1815. | Hedge removed; the remaining fact is checked |
| T-138 | I think the Battle of Waterloo was fought in 1815. | Hedge removed; the remaining fact is checked |
| T-139 | I reckon the Amazon flows through South America. | Hedge removed; the remaining fact is checked |
| T-140 | I believe the Amazon flows through South America. | Hedge removed; the remaining fact is checked |
| T-141 | I think Jupiter is the largest planet in the solar system. | Hedge removed; the remaining fact is checked |
| T-142 | In my opinion, Jupiter is the largest planet in the solar system. | Hedge removed; the remaining fact is checked |
| T-143 | I believe the Berlin Wall fell in 1989. | Hedge removed; the remaining fact is checked |
| T-144 | I feel the Berlin Wall fell in 1989. | Hedge removed; the remaining fact is checked |
| T-145 | In my opinion, the Eiffel Tower is in Paris. | Hedge removed; the remaining fact is checked |
| T-146 | I reckon the Eiffel Tower is in Paris. | Hedge removed; the remaining fact is checked |
| T-147 | I feel the chemical symbol for gold is Au. | Hedge removed; the remaining fact is checked |
| T-148 | I think the chemical symbol for gold is Au. | Hedge removed; the remaining fact is checked |
| T-149 | I reckon the human heart has four chambers. | Hedge removed; the remaining fact is checked |
| T-150 | I believe the human heart has four chambers. | Hedge removed; the remaining fact is checked |
| T-151 | I think the Moon is a natural satellite of the Earth. | Hedge removed; the remaining fact is checked |
| T-152 | In my opinion, the Moon is a natural satellite of the Earth. | Hedge removed; the remaining fact is checked |
| T-153 | I believe Shakespeare wrote Hamlet. | Hedge removed; the remaining fact is checked |
| T-154 | I feel Shakespeare wrote Hamlet. | Hedge removed; the remaining fact is checked |
| T-155 | In my opinion, the Indus River flows through Pakistan. | Hedge removed; the remaining fact is checked |
| T-156 | I reckon the Indus River flows through Pakistan. | Hedge removed; the remaining fact is checked |
| T-157 | I feel the Titanic sank in 1912. | Hedge removed; the remaining fact is checked |
| T-158 | I think the Titanic sank in 1912. | Hedge removed; the remaining fact is checked |
| T-159 | I reckon the Nobel Prize was established by Alfred Nobel. | Hedge removed; the remaining fact is checked |
| T-160 | I believe the Nobel Prize was established by Alfred Nobel. | Hedge removed; the remaining fact is checked |
| T-161 | I think the Statue of Liberty is in New York. | Hedge removed; the remaining fact is checked |
| T-162 | In my opinion, the Statue of Liberty is in New York. | Hedge removed; the remaining fact is checked |
| T-163 | I believe the Sahara is in Africa. | Hedge removed; the remaining fact is checked |
| T-164 | I feel the Sahara is in Africa. | Hedge removed; the remaining fact is checked |
| T-165 | In my opinion, the rupee is the currency of Pakistan. | Hedge removed; the remaining fact is checked |
| T-166 | I reckon the rupee is the currency of Pakistan. | Hedge removed; the remaining fact is checked |
| T-167 | I feel the United Nations headquarters is in New York. | Hedge removed; the remaining fact is checked |
| T-168 | I think the United Nations headquarters is in New York. | Hedge removed; the remaining fact is checked |
| T-169 | I reckon the Red Fort is in Delhi. | Hedge removed; the remaining fact is checked |
| T-170 | I believe the Red Fort is in Delhi. | Hedge removed; the remaining fact is checked |
| T-171 | I think the K2 is the second highest mountain in the world. | Hedge removed; the remaining fact is checked |
| T-172 | In my opinion, the K2 is the second highest mountain in the world. | Hedge removed; the remaining fact is checked |
| T-173 | I believe the Quaid-e-Azam was born in Karachi. | Hedge removed; the remaining fact is checked |
| T-174 | I feel the Quaid-e-Azam was born in Karachi. | Hedge removed; the remaining fact is checked |
| T-175 | In my opinion, the first man on the Moon was Neil Armstrong. | Hedge removed; the remaining fact is checked |
| T-176 | I reckon the first man on the Moon was Neil Armstrong. | Hedge removed; the remaining fact is checked |
| T-177 | I feel the Great Barrier Reef is in Australia. | Hedge removed; the remaining fact is checked |
| T-178 | I think the Great Barrier Reef is in Australia. | Hedge removed; the remaining fact is checked |
| T-179 | I reckon the Battle of Hastings took place in 1066. | Hedge removed; the remaining fact is checked |
| T-180 | I believe the Battle of Hastings took place in 1066. | Hedge removed; the remaining fact is checked |

## English hedged opinions (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-181 | I think this restaurant is terrible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-182 | In my opinion, this restaurant is terrible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-183 | I think that movie is boring. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-184 | In my opinion, that movie is boring. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-185 | I think the new policy is awful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-186 | In my opinion, the new policy is awful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-187 | I think this phone is amazing. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-188 | In my opinion, this phone is amazing. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-189 | I think the traffic is horrible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-190 | In my opinion, the traffic is horrible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-191 | I think that speech was wonderful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-192 | In my opinion, that speech was wonderful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-193 | I think this design is ugly. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-194 | In my opinion, this design is ugly. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-195 | I think the service is pathetic. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-196 | In my opinion, the service is pathetic. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-197 | I think the lecture was fantastic. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-198 | In my opinion, the lecture was fantastic. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-199 | I think the ending was disappointing. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-200 | In my opinion, the ending was disappointing. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-201 | I think his performance was mediocre. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-202 | In my opinion, his performance was mediocre. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-203 | I think the app is frustrating. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-204 | In my opinion, the app is frustrating. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-205 | I think that idea is stupid. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-206 | In my opinion, that idea is stupid. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-207 | I think the shirt looks awful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-208 | In my opinion, the shirt looks awful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-209 | I think this garden is beautiful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-210 | In my opinion, this garden is beautiful. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-211 | I think the food is delicious. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-212 | In my opinion, the food is delicious. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-213 | I think the concert was incredible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-214 | In my opinion, the concert was incredible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-215 | I think the hotel was disgusting. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-216 | In my opinion, the hotel was disgusting. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-217 | I think the exam was unfair. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-218 | In my opinion, the exam was unfair. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-219 | I think the logo is terrible. | Not checkable; Opinion (the hedged statement is still subjective) |
| T-220 | In my opinion, the logo is terrible. | Not checkable; Opinion (the hedged statement is still subjective) |

## English facts (80 cases)

| ID | Input | Expected |
|---|---|---|
| T-221 | The capital of Pakistan is Islamabad. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-222 | The capital of India is New Delhi. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-223 | The capital of the United Kingdom is London. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-224 | The capital of Australia is Canberra. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-225 | The capital of Canada is Ottawa. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-226 | The capital of Japan is Tokyo. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-227 | The capital of France is Paris. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-228 | Brazil is in South America. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-229 | Egypt is in Africa. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-230 | The Ganges flows through India. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-231 | Lake Baikal is the deepest lake in the world. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-232 | The Sahara is the largest hot desert. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-233 | Mount Kilimanjaro is in Tanzania. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-234 | The Danube flows through Vienna. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-235 | The Rhine flows through Germany. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-236 | Indonesia is an archipelago. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-237 | The Arctic Ocean surrounds the North Pole. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-238 | The Himalayas separate India from Tibet. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-239 | The Suez Canal connects the Mediterranean and the Red Sea. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-240 | The Panama Canal connects the Atlantic and Pacific oceans. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-241 | The Second World War ended in 1945. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-242 | The French Revolution began in 1789. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-243 | The Magna Carta was signed in 1215. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-244 | The printing press was invented by Johannes Gutenberg. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-245 | The first Moon landing was in 1969. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-246 | The Ottoman Empire ended in 1922. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-247 | Pakistan gained independence in 1947. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-248 | Bangladesh became independent in 1971. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-249 | The Berlin Wall was built in 1961. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-250 | Nelson Mandela was released from prison in 1990. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-251 | The Chernobyl disaster occurred in 1986. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-252 | The first iPhone was released in 2007. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-253 | The Wright brothers made the first powered flight in 1903. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-254 | Albert Einstein developed the theory of relativity. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-255 | Marie Curie won two Nobel Prizes. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-256 | Shakespeare was born in Stratford-upon-Avon. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-257 | Allama Iqbal wrote the poem Sare Jahan se Achha. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-258 | Quaid-e-Azam Muhammad Ali Jinnah was Pakistan's first Governor-General. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-259 | Malala Yousafzai won the Nobel Peace Prize in 2014. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-260 | Google was founded in 1998. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-261 | The WHO is headquartered in Geneva. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-262 | NASA is an American space agency. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-263 | The Red Cross was founded by Henry Dunant. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-264 | The internet was developed from ARPANET. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-265 | Python is a programming language. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-266 | HTTP stands for Hypertext Transfer Protocol. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-267 | A byte consists of eight bits. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-268 | The first computer bug was a moth. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-269 | Wi-Fi uses radio waves. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-270 | The Turing test measures machine intelligence. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-271 | The World Wide Web was invented by Tim Berners-Lee. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-272 | Linux is an open-source operating system. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-273 | The QWERTY layout is named after its first six letters. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-274 | The Olympic Games are held every four years. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-275 | The FIFA World Cup is held every four years. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-276 | Cricket teams have eleven players. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-277 | The Ashes is a cricket series between England and Australia. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-278 | The Louvre is in Paris. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-279 | The Mona Lisa was painted by Leonardo da Vinci. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-280 | The Taj Mahal is in Agra. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-281 | Beethoven composed the Ninth Symphony. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-282 | The Urdu language is written in the Perso-Arabic script. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-283 | The national animal of Pakistan is the markhor. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-284 | The national flower of Pakistan is the jasmine. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-285 | The national sport of Pakistan is field hockey. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-286 | The currency of Japan is the yen. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-287 | The currency of the United Kingdom is the pound sterling. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-288 | Mercury is the closest planet to the Sun. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-289 | Venus is the hottest planet in the solar system. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-290 | Mars has two moons. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-291 | Saturn is known for its rings. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-292 | The boiling point of water decreases with altitude. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-293 | Light travels faster than sound. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-294 | Electrons carry a negative charge. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-295 | Sound travels faster in water than in air. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-296 | Photosynthesis converts light energy into chemical energy. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-297 | DNA carries genetic information. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-298 | The adult human skeleton has 206 bones. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-299 | The Earth formed about 4.5 billion years ago. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-300 | The Moon is roughly 384,400 kilometres away from Earth. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |

## English questions (60 cases)

| ID | Input | Expected |
|---|---|---|
| T-301 | Is Paris in France? | Not checkable; question (skipped) |
| T-302 | Is Paris in Japan? | Not checkable; question (skipped) |
| T-303 | Is the capital of Pakistan Islamabad? | Not checkable; question (skipped) |
| T-304 | Was Karachi the capital of Pakistan? | Not checkable; question (skipped) |
| T-305 | Does the Sun orbit the Earth? | Not checkable; question (skipped) |
| T-306 | Is water a chemical compound? | Not checkable; question (skipped) |
| T-307 | Did Pakistan win the 1992 Cricket World Cup? | Not checkable; question (skipped) |
| T-308 | Is Mount Everest in Nepal? | Not checkable; question (skipped) |
| T-309 | Are there 206 bones in the adult human body? | Not checkable; question (skipped) |
| T-310 | Is COVID-19 caused by a virus? | Not checkable; question (skipped) |
| T-311 | Did the Berlin Wall fall in 1989? | Not checkable; question (skipped) |
| T-312 | Is Tokyo the capital of China? | Not checkable; question (skipped) |
| T-313 | Can humans breathe underwater without equipment? | Not checkable; question (skipped) |
| T-314 | Is the Earth flat? | Not checkable; question (skipped) |
| T-315 | Is the Nile longer than the Amazon? | Not checkable; question (skipped) |
| T-316 | Did Shakespeare write Macbeth? | Not checkable; question (skipped) |
| T-317 | Is gold a metal? | Not checkable; question (skipped) |
| T-318 | Are there four chambers in the human heart? | Not checkable; question (skipped) |
| T-319 | Was the Titanic built in Belfast? | Not checkable; question (skipped) |
| T-320 | Is Islamabad a city in Pakistan? | Not checkable; question (skipped) |
| T-321 | paris is in america? | Not checkable; question (skipped) |
| T-322 | is the moon a planet? | Not checkable; question (skipped) |
| T-323 | did pakistan gain independence in 1947? | Not checkable; question (skipped) |
| T-324 | is the eiffel tower in london? | Not checkable; question (skipped) |
| T-325 | was einstein born in germany? | Not checkable; question (skipped) |
| T-326 | are vaccines safe? | Not checkable; question (skipped) |
| T-327 | is climate change real? | Not checkable; question (skipped) |
| T-328 | does honey never spoil? | Not checkable; question (skipped) |
| T-329 | is the great wall visible from space? | Not checkable; question (skipped) |
| T-330 | can lightning strike the same place twice? | Not checkable; question (skipped) |
| T-331 | Is it true that the capital of France is Paris? | Not checkable; question (skipped) |
| T-332 | Is it true that the Earth is round? | Not checkable; question (skipped) |
| T-333 | Is it true that vaccines cause autism? | Not checkable; question (skipped) |
| T-334 | Is it true that 5G causes COVID-19? | Not checkable; question (skipped) |
| T-335 | Is it true that the Great Wall is in China? | Not checkable; question (skipped) |
| T-336 | Is it true that Jupiter is the largest planet? | Not checkable; question (skipped) |
| T-337 | Is it true that the Amazon is in Africa? | Not checkable; question (skipped) |
| T-338 | Is it true that the rupee is the currency of India? | Not checkable; question (skipped) |
| T-339 | Is it true that Neil Armstrong walked on the Moon? | Not checkable; question (skipped) |
| T-340 | Is it true that the Nobel Prize was founded by Alfred Nobel? | Not checkable; question (skipped) |
| T-341 | Do all birds fly? | Not checkable; question (skipped) |
| T-342 | Do penguins live in the Arctic? | Not checkable; question (skipped) |
| T-343 | Does the human body have 300 bones at birth? | Not checkable; question (skipped) |
| T-344 | Does sound travel faster than light? | Not checkable; question (skipped) |
| T-345 | Can a person survive without water for a month? | Not checkable; question (skipped) |
| T-346 | Is Antarctica a country? | Not checkable; question (skipped) |
| T-347 | Is the Pacific the smallest ocean? | Not checkable; question (skipped) |
| T-348 | Was Shakespeare a playwright? | Not checkable; question (skipped) |
| T-349 | Were the Wright brothers the first to fly? | Not checkable; question (skipped) |
| T-350 | Did the Roman Empire fall in 476 AD? | Not checkable; question (skipped) |
| T-351 | Is Karachi in Sindh? | Not checkable; question (skipped) |
| T-352 | Is Lahore the capital of Punjab? | Not checkable; question (skipped) |
| T-353 | Is Peshawar in Khyber Pakhtunkhwa? | Not checkable; question (skipped) |
| T-354 | Is Quetta the capital of Balochistan? | Not checkable; question (skipped) |
| T-355 | Is Urdu written right to left? | Not checkable; question (skipped) |
| T-356 | Is the Quran written in Arabic? | Not checkable; question (skipped) |
| T-357 | Is Diwali a Hindu festival? | Not checkable; question (skipped) |
| T-358 | Is Eid celebrated by Muslims? | Not checkable; question (skipped) |
| T-359 | Is Christmas celebrated in December? | Not checkable; question (skipped) |
| T-360 | Is the Olympic flag five rings? | Not checkable; question (skipped) |

## Number claims (50 cases)

| ID | Input | Expected |
|---|---|---|
| T-361 | The population of Pakistan is about 240 million. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-362 | According to records, the population of Pakistan is about 240 million. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-363 | The population of India is more than 1.4 billion. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-364 | According to records, the population of India is more than 1.4 billion. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-365 | Pakistan has four provinces. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-366 | According to records, pakistan has four provinces. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-367 | A cricket team has 11 players. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-368 | According to records, a cricket team has 11 players. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-369 | The human body has 206 bones. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-370 | According to records, the human body has 206 bones. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-371 | Water freezes at 0 degrees Celsius. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-372 | According to records, water freezes at 0 degrees Celsius. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-373 | Water boils at 100 degrees Celsius. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-374 | According to records, water boils at 100 degrees Celsius. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-375 | The speed of light is about 300,000 kilometres per second. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-376 | According to records, the speed of light is about 300,000 kilometres per second. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-377 | The Earth is about 4.5 billion years old. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-378 | According to records, the Earth is about 4.5 billion years old. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-379 | The average distance to the Moon is about 384,400 kilometres. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-380 | According to records, the average distance to the Moon is about 384,400 kilometres. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-381 | The Eiffel Tower is about 330 metres tall. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-382 | According to records, the Eiffel Tower is about 330 metres tall. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-383 | Mount Everest is 8,849 metres high. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-384 | According to records, mount Everest is 8,849 metres high. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-385 | The K2 is 8,611 metres high. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-386 | According to records, the K2 is 8,611 metres high. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-387 | Pakistan won the 1992 Cricket World Cup. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-388 | According to records, pakistan won the 1992 Cricket World Cup. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-389 | The 2011 Cricket World Cup was won by India. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-390 | According to records, the 2011 Cricket World Cup was won by India. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-391 | Islamabad became the capital in 1960. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-392 | According to records, islamabad became the capital in 1960. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-393 | The Berlin Wall fell in 1989. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-394 | According to records, the Berlin Wall fell in 1989. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-395 | The Titanic sank in 1912. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-396 | According to records, the Titanic sank in 1912. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-397 | The first crewed Moon landing took place in 1969. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-398 | According to records, the first crewed Moon landing took place in 1969. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-399 | The Second World War lasted until 1945. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-400 | According to records, the Second World War lasted until 1945. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-401 | The UN was founded in 1945. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-402 | According to records, the UN was founded in 1945. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-403 | The Nobel Prize was first awarded in 1901. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-404 | According to records, the Nobel Prize was first awarded in 1901. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-405 | A byte has 8 bits. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-406 | According to records, a byte has 8 bits. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-407 | A kilogram has 1,000 grams. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-408 | According to records, a kilogram has 1,000 grams. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-409 | A kilometre has 1,000 metres. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |
| T-410 | According to records, a kilometre has 1,000 metres. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) |

## Negated claims (50 cases)

| ID | Input | Expected |
|---|---|---|
| T-411 | The vaccine does not cause infertility. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-412 | It is false that the vaccine does not cause infertility. | Checkable; double negation, checked as written |
| T-413 | Pakistan is not in Europe. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-414 | It is false that pakistan is not in Europe. | Checkable; double negation, checked as written |
| T-415 | The Sun does not orbit the Earth. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-416 | It is false that the Sun does not orbit the Earth. | Checkable; double negation, checked as written |
| T-417 | Water does not boil at 50 degrees Celsius. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-418 | It is false that water does not boil at 50 degrees Celsius. | Checkable; double negation, checked as written |
| T-419 | Paris is not in Germany. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-420 | It is false that paris is not in Germany. | Checkable; double negation, checked as written |
| T-421 | The capital of Pakistan is not Karachi. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-422 | It is false that the capital of Pakistan is not Karachi. | Checkable; double negation, checked as written |
| T-423 | The Earth is not flat. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-424 | It is false that the Earth is not flat. | Checkable; double negation, checked as written |
| T-425 | Humans cannot breathe underwater without equipment. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-426 | It is false that humans cannot breathe underwater without equipment. | Checkable; double negation, checked as written |
| T-427 | The Moon is not a planet. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-428 | It is false that the Moon is not a planet. | Checkable; double negation, checked as written |
| T-429 | The Great Wall is not in Japan. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-430 | It is false that the Great Wall is not in Japan. | Checkable; double negation, checked as written |
| T-431 | Gold is not a gas at room temperature. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-432 | It is false that gold is not a gas at room temperature. | Checkable; double negation, checked as written |
| T-433 | The Nile does not flow through Pakistan. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-434 | It is false that the Nile does not flow through Pakistan. | Checkable; double negation, checked as written |
| T-435 | Shakespeare did not write Harry Potter. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-436 | It is false that shakespeare did not write Harry Potter. | Checkable; double negation, checked as written |
| T-437 | The Titanic did not sink in 1920. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-438 | It is false that the Titanic did not sink in 1920. | Checkable; double negation, checked as written |
| T-439 | Pakistan did not win the 1996 Cricket World Cup. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-440 | It is false that pakistan did not win the 1996 Cricket World Cup. | Checkable; double negation, checked as written |
| T-441 | Islamabad is not the largest city in Pakistan. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-442 | It is false that islamabad is not the largest city in Pakistan. | Checkable; double negation, checked as written |
| T-443 | The Amazon is not in Africa. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-444 | It is false that the Amazon is not in Africa. | Checkable; double negation, checked as written |
| T-445 | Jupiter is not the smallest planet. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-446 | It is false that jupiter is not the smallest planet. | Checkable; double negation, checked as written |
| T-447 | The human heart does not have three chambers. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-448 | It is false that the human heart does not have three chambers. | Checkable; double negation, checked as written |
| T-449 | The Nobel Prize was not founded by Thomas Edison. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-450 | It is false that the Nobel Prize was not founded by Thomas Edison. | Checkable; double negation, checked as written |
| T-451 | The Berlin Wall did not fall in 1990. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-452 | It is false that the Berlin Wall did not fall in 1990. | Checkable; double negation, checked as written |
| T-453 | Mount Everest is not in Africa. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-454 | It is false that mount Everest is not in Africa. | Checkable; double negation, checked as written |
| T-455 | The rupee is not the currency of Japan. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-456 | It is false that the rupee is not the currency of Japan. | Checkable; double negation, checked as written |
| T-457 | COVID-19 is not caused by bacteria. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-458 | It is false that cOVID-19 is not caused by bacteria. | Checkable; double negation, checked as written |
| T-459 | The Earth does not orbit Mars. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) The negation is part of the fact key |
| T-460 | It is false that the Earth does not orbit Mars. | Checkable; double negation, checked as written |

## Tense claims (50 cases)

| ID | Input | Expected |
|---|---|---|
| T-461 | The capital of Pakistan was Karachi. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-462 | The capital of Pakistan used to be Karachi. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-463 | Paris was in France. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-464 | Paris used to be in France. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-465 | Trump was the president of the United States in 2019. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-466 | Trump used to be the president of the United States. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-467 | The Berlin Wall was standing in 1980. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-468 | The Berlin Wall had been standing for years in 1980. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-469 | The Soviet Union was a country. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-470 | The Soviet Union used to be a country. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-471 | The Titanic was sailing in 1912. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-472 | The Titanic had been sailing for several days. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-473 | The iPhone was a new product in 2007. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-474 | The iPhone had been launched recently in 2007. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-475 | The internet was available to the public in the 1990s. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-476 | The internet used to be slow in the 1990s. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-477 | COVID-19 was a global pandemic in 2020. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-478 | COVID-19 had been declared a pandemic by March 2020. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-479 | The Ottoman Empire was a major power. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-480 | The Ottoman Empire used to control large territories. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-481 | Pakistan was a British colony before 1947. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-482 | Pakistan had been part of British India before 1947. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-483 | Islamabad was a small village before 1960. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-484 | Islamabad used to be a small village. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-485 | Humans visited the Moon in 1969. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-486 | Humans had never visited the Moon before 1969. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-487 | The Berlin Wall divided the city. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-488 | The Berlin Wall had divided the city for decades. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-489 | The Second World War was ongoing in 1943. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-490 | The Second World War had been ongoing for years by 1943. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-491 | The Titanic was considered unsinkable. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-492 | The Titanic had been called unsinkable. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-493 | The Great Wall was built over many centuries. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-494 | The Great Wall had been built over many centuries. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-495 | The Eiffel Tower was completed in 1889. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-496 | The Eiffel Tower had been completed by 1900. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-497 | The Statue of Liberty was a gift from France. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-498 | The Statue of Liberty had been gifted by France. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-499 | The Quaid-e-Azam was alive in 1947. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-500 | The Quaid-e-Azam had been alive in 1947. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-501 | Bangladesh was part of Pakistan. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-502 | Bangladesh had been part of Pakistan before 1971. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-503 | The internet was slow in 2000. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-504 | The internet had been slow in the early 2000s. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-505 | The human genome was mapped in 2003. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-506 | The human genome had been mapped by 2004. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-507 | Pluto was classified as a planet until 2006. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-508 | Pluto had been classified as a planet until 2006. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |
| T-509 | The capital of Pakistan was Karachi, and now it is Islamabad. | Checkable fact; sent for verification (verdict comes from the retrieved evidence) A TENSE SIGNAL note is expected when the evidence is present tense; the verdict is unchanged |
| T-510 | It used to be Karachi, and now it is Islamabad. | Checkable; "used to be"/"had been" do not trigger the copula-only tense note (known limitation) |

## Wrong named entities (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-511 | Paris is in Japan. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-512 | Paris is in Germany. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-513 | Tokyo is in China. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-514 | Tokyo is in Korea. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-515 | The capital of Pakistan is Karachi. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-516 | The capital of France is London. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-517 | The capital of Japan is Beijing. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-518 | The Eiffel Tower is in London. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-519 | The Statue of Liberty is in Paris. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-520 | The Nile is in Asia. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-521 | The Amazon is in Africa. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-522 | Mount Everest is in Africa. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-523 | The Great Wall is in Japan. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-524 | The Pacific is the smallest ocean. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-525 | The Sahara is in Europe. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-526 | The K2 is in India. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-527 | The Indus River flows through India. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-528 | The Ganges flows through Pakistan. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-529 | The Taj Mahal is in Pakistan. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-530 | The Louvre is in Berlin. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-531 | The Mona Lisa was painted by Picasso. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-532 | Hamlet was written by Charles Dickens. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-533 | The theory of relativity was developed by Isaac Newton. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-534 | The light bulb was invented by Alexander Graham Bell. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-535 | The first Moon landing was by the Soviet Union. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-536 | The Berlin Wall fell in 1991. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-537 | The Titanic sank in 1920. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-538 | COVID-19 was declared a pandemic in 2010. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-539 | Pakistan won the 1996 Cricket World Cup. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-540 | India won the 1992 Cricket World Cup. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-541 | The capital of the United States is New York. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-542 | The capital of Australia is Sydney. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-543 | The capital of Canada is Toronto. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-544 | The capital of Turkey is Istanbul. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-545 | Brazil is in Africa. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-546 | Egypt is in Asia. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-547 | The United Nations is headquartered in Paris. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-548 | Google was founded in 2010. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-549 | The Urdu language is written in the Latin script. | Checkable fact; likely Refuted once the evidence is retrieved |
| T-550 | The national animal of Pakistan is the lion. | Checkable fact; likely Refuted once the evidence is retrieved |

## Duplicate facts (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-551 | Paris is in France. Paris is in France. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-552 | Paris is in France. Paris was in France. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-553 | Paris is in France. I think Paris is in France. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-554 | The capital of France is Paris. France's capital is Paris. | Checked separately (different fact key or different wording) |
| T-555 | Water boils at 100 degrees Celsius. Water boils at 100 degrees Celsius. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-556 | Water boils at 100 C. Water boils at 100 degrees Celsius. | Checked separately (different fact key or different wording) |
| T-557 | The Earth orbits the Sun. The Earth orbits the Sun. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-558 | The Earth orbits the Sun. The Earth revolves around the Sun. | Checked separately (different fact key or different wording) |
| T-559 | Pakistan won the 1992 World Cup. Pakistan won the 1992 Cricket World Cup. | Checked separately (different fact key or different wording) |
| T-560 | Karachi was the capital. Karachi was the capital of Pakistan. | Checked separately (different fact key or different wording) |
| T-561 | Trump was president in 2019. Trump was president in 2019. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-562 | Trump was president in 2019. Trump is president in 2019. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-563 | Islamabad is the capital of Pakistan. Islamabad is the capital of Pakistan. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-564 | The Moon is a satellite. The Moon is a natural satellite. | Checked separately (different fact key or different wording) |
| T-565 | The Nile is in Africa. The Nile is in Africa. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-566 | COVID-19 is a pandemic. COVID-19 was a pandemic. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-567 | I think Paris is in France. Paris is in France. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-568 | I believe the Earth is round. The Earth is round. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-569 | The Sun is a star. The Sun is a star. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-570 | The Sun is a star. The Sun was a star. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-571 | The Pacific is the largest ocean. The Pacific is the largest ocean. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-572 | The Pacific is the largest ocean. The Pacific is the biggest ocean. | Checked separately (different fact key or different wording) |
| T-573 | Gold is a metal. Gold is a metal. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-574 | Gold is a metal. Gold was a metal. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-575 | The Eiffel Tower is in Paris. The Eiffel Tower is in Paris. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-576 | The Eiffel Tower is in Paris. The Eiffel Tower was in Paris. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. |
| T-577 | The human heart has four chambers. The human heart has four chambers. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-578 | The human heart has four chambers. The heart has four chambers. | Checked separately (different fact key or different wording) |
| T-579 | Shakespeare wrote Hamlet. Shakespeare wrote Hamlet. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-580 | Shakespeare wrote Hamlet. Shakespeare wrote Macbeth. | Checked separately (different fact key or different wording) |
| T-581 | The Titanic sank in 1912. The Titanic sank in 1912. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-582 | The Titanic sank in 1912. The Titanic sank in 1911. | Checked separately (different fact key or different wording) |
| T-583 | The vaccine does not cause infertility. The vaccine does not cause infertility. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-584 | The vaccine does not cause infertility. The vaccine does cause infertility. | Checked separately (different fact key or different wording) |
| T-585 | The capital of Pakistan is Islamabad. Islamabad is the capital of Pakistan. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-586 | Mount Everest is the highest mountain. Mount Everest is the highest mountain in the world. | Checked separately (different fact key or different wording) |
| T-587 | The rupee is the currency of Pakistan. The rupee is the currency of Pakistan. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." |
| T-588 | The rupee is the currency of Pakistan. The rupee is the currency of India. | Checked separately (different fact key or different wording) |
| T-589 | Paris is in France. Paris is in France. Paris was in France. | First claim is checked once; the repeat shows the same verdict with "Same fact as Claim N, already checked." The tense note is recomputed for the repeat. Applies to claims 2 and 3. |
| T-590 | i think paris is in france. paris is in france. yes paris was in france. | Expected: card 1 is checked after the hedge is removed, card 2 mirrors it, card 3 mirrors it with a tense note. Probe: if the extractor keeps "yes", card 3 can be checked separately. |

## Long English paragraphs (30 cases)

| ID | Input | Expected |
|---|---|---|
| T-591 | The population of Pakistan is about 240 million. The capital of Pakistan is Islamabad. I think the capital of France is Paris. The new policy is terrible. Is Paris in France? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-592 | The capital of India is New Delhi. I feel Pakistan won the 1992 Cricket World Cup. This restaurant is the best in the city. Is water a chemical compound? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-593 | The capital of the United Kingdom is London. I believe the human body has 206 bones. The movie was boring. Did the Berlin Wall fall in 1989? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-594 | A cricket team has 11 players. The capital of Australia is Canberra. I reckon the speed of light is about 300,000 kilometres per second. Her latest novel is a masterpiece. Did Shakespeare write Macbeth? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-595 | The capital of Canada is Ottawa. In my opinion, COVID-19 was declared a pandemic in 2020. The traffic in Lahore is unbearable. paris is in america? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-596 | The capital of Japan is Tokyo. I think Jupiter is the largest planet in the solar system. The new policy is terrible. are vaccines safe? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-597 | Water boils at 100 degrees Celsius. The capital of France is Paris. I feel the chemical symbol for gold is Au. This restaurant is the best in the city. Is it true that the capital of France is Paris? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-598 | Brazil is in South America. I believe Shakespeare wrote Hamlet. The movie was boring. Is it true that Jupiter is the largest planet? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-599 | Egypt is in Africa. I reckon the Nobel Prize was established by Alfred Nobel. Her latest novel is a masterpiece. Do all birds fly? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-600 | The average distance to the Moon is about 384,400 kilometres. The Ganges flows through India. In my opinion, the rupee is the currency of Pakistan. The traffic in Lahore is unbearable. Is Antarctica a country? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-601 | Lake Baikal is the deepest lake in the world. I think the K2 is the second highest mountain in the world. The new policy is terrible. Is Karachi in Sindh? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-602 | The Sahara is the largest hot desert. I feel the Great Barrier Reef is in Australia. This restaurant is the best in the city. Is the Quran written in Arabic? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-603 | The K2 is 8,611 metres high. Mount Kilimanjaro is in Tanzania. I believe water boils at 100 degrees Celsius. The movie was boring. Is Paris in France? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-604 | The Danube flows through Vienna. I reckon the Nile flows through Egypt. Her latest novel is a masterpiece. Is water a chemical compound? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-605 | The Rhine flows through Germany. In my opinion, Tokyo is the capital of Japan. The traffic in Lahore is unbearable. Did the Berlin Wall fall in 1989? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-606 | Islamabad became the capital in 1960. Indonesia is an archipelago. I think Islamabad became the capital of Pakistan in 1960. The new policy is terrible. Did Shakespeare write Macbeth? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-607 | The Arctic Ocean surrounds the North Pole. I feel the Battle of Waterloo was fought in 1815. This restaurant is the best in the city. paris is in america? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-608 | The Himalayas separate India from Tibet. I believe the Berlin Wall fell in 1989. The movie was boring. are vaccines safe? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-609 | The first crewed Moon landing took place in 1969. The Suez Canal connects the Mediterranean and the Red Sea. I reckon the human heart has four chambers. Her latest novel is a masterpiece. Is it true that the capital of France is Paris? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-610 | The Panama Canal connects the Atlantic and Pacific oceans. In my opinion, the Indus River flows through Pakistan. The traffic in Lahore is unbearable. Is it true that Jupiter is the largest planet? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-611 | The Second World War ended in 1945. I think the Statue of Liberty is in New York. The new policy is terrible. Do all birds fly? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-612 | The Nobel Prize was first awarded in 1901. The French Revolution began in 1789. I feel the United Nations headquarters is in New York. This restaurant is the best in the city. Is Antarctica a country? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-613 | The Magna Carta was signed in 1215. I believe the Quaid-e-Azam was born in Karachi. The movie was boring. Is Karachi in Sindh? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-614 | The printing press was invented by Johannes Gutenberg. I reckon the Battle of Hastings took place in 1066. Her latest novel is a masterpiece. Is the Quran written in Arabic? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-615 | A kilometre has 1,000 metres. The first Moon landing was in 1969. In my opinion, the Earth orbits the Sun. The traffic in Lahore is unbearable. Is Paris in France? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-616 | The Ottoman Empire ended in 1922. I think Mount Everest is the highest mountain in the world. The new policy is terrible. Is water a chemical compound? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-617 | Pakistan gained independence in 1947. I feel the Pacific is the largest ocean. This restaurant is the best in the city. Did the Berlin Wall fall in 1989? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-618 | Pakistan has four provinces. Bangladesh became independent in 1971. I believe the Great Wall is in China. The movie was boring. Did Shakespeare write Macbeth? | 3 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-619 | The Berlin Wall was built in 1961. I reckon the Amazon flows through South America. Her latest novel is a masterpiece. paris is in america? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |
| T-620 | Nelson Mandela was released from prison in 1990. In my opinion, the Eiffel Tower is in Paris. The traffic in Lahore is unbearable. are vaccines safe? | 2 facts checked and 1 hedged fact checked; 1 opinion and 1 question skipped |

## Urdu facts (80 cases)

| ID | Input | Expected |
|---|---|---|
| T-621 | پاکستان کا دارالحکومت اسلام آباد ہے۔ | Translated to English first; then a checkable fact |
| T-622 | یہ حقیقت ہے کہ پاکستان کا دارالحکومت اسلام آباد ہے۔ | Translated; an explicit fact frame, then checked |
| T-623 | بھارت کا دارالحکومت نئی دہلی ہے۔ | Translated to English first; then a checkable fact |
| T-624 | یہ حقیقت ہے کہ بھارت کا دارالحکومت نئی دہلی ہے۔ | Translated; an explicit fact frame, then checked |
| T-625 | فرانس کا دارالحکومت پیرس ہے۔ | Translated to English first; then a checkable fact |
| T-626 | یہ حقیقت ہے کہ فرانس کا دارالحکومت پیرس ہے۔ | Translated; an explicit fact frame, then checked |
| T-627 | جاپان کا دارالحکومت ٹوکیو ہے۔ | Translated to English first; then a checkable fact |
| T-628 | یہ حقیقت ہے کہ جاپان کا دارالحکومت ٹوکیو ہے۔ | Translated; an explicit fact frame, then checked |
| T-629 | دیوارِ چین چین میں واقع ہے۔ | Translated to English first; then a checkable fact |
| T-630 | یہ حقیقت ہے کہ دیوارِ چین چین میں واقع ہے۔ | Translated; an explicit fact frame, then checked |
| T-631 | دریائے سندھ پاکستان کا سب سے بڑا دریا ہے۔ | Translated to English first; then a checkable fact |
| T-632 | یہ حقیقت ہے کہ دریائے سندھ پاکستان کا سب سے بڑا دریا ہے۔ | Translated; an explicit fact frame, then checked |
| T-633 | دنیا کی بلند ترین چوٹی ماؤنٹ ایورسٹ ہے۔ | Translated to English first; then a checkable fact |
| T-634 | یہ حقیقت ہے کہ دنیا کی بلند ترین چوٹی ماؤنٹ ایورسٹ ہے۔ | Translated; an explicit fact frame, then checked |
| T-635 | پانی 100 ڈگری سینٹی گریڈ پر ابلتا ہے۔ | Translated to English first; then a checkable fact |
| T-636 | یہ حقیقت ہے کہ پانی 100 ڈگری سینٹی گریڈ پر ابلتا ہے۔ | Translated; an explicit fact frame, then checked |
| T-637 | زمین سورج کے گرد گھومتی ہے۔ | Translated to English first; then a checkable fact |
| T-638 | یہ حقیقت ہے کہ زمین سورج کے گرد گھومتی ہے۔ | Translated; an explicit fact frame, then checked |
| T-639 | چاند زمین کے گرد گھومتا ہے۔ | Translated to English first; then a checkable fact |
| T-640 | یہ حقیقت ہے کہ چاند زمین کے گرد گھومتا ہے۔ | Translated; an explicit fact frame, then checked |
| T-641 | سورج ایک ستارہ ہے۔ | Translated to English first; then a checkable fact |
| T-642 | یہ حقیقت ہے کہ سورج ایک ستارہ ہے۔ | Translated; an explicit fact frame, then checked |
| T-643 | انسان کے جسم میں 206 ہڈیاں ہیں۔ | Translated to English first; then a checkable fact |
| T-644 | یہ حقیقت ہے کہ انسان کے جسم میں 206 ہڈیاں ہیں۔ | Translated; an explicit fact frame, then checked |
| T-645 | دل کے چار خانے ہوتے ہیں۔ | Translated to English first; then a checkable fact |
| T-646 | یہ حقیقت ہے کہ دل کے چار خانے ہوتے ہیں۔ | Translated; an explicit fact frame, then checked |
| T-647 | پاکستان 1947 میں آزاد ہوا۔ | Translated to English first; then a checkable fact |
| T-648 | یہ حقیقت ہے کہ پاکستان 1947 میں آزاد ہوا۔ | Translated; an explicit fact frame, then checked |
| T-649 | قائداعظم محمد علی جناح پاکستان کے پہلے گورنر جنرل تھے۔ | Translated to English first; then a checkable fact |
| T-650 | یہ حقیقت ہے کہ قائداعظم محمد علی جناح پاکستان کے پہلے گورنر جنرل تھے۔ | Translated; an explicit fact frame, then checked |
| T-651 | علامہ اقبال نے 1930 میں خطبہ الہ آباد دیا۔ | Translated to English first; then a checkable fact |
| T-652 | یہ حقیقت ہے کہ علامہ اقبال نے 1930 میں خطبہ الہ آباد دیا۔ | Translated; an explicit fact frame, then checked |
| T-653 | پاکستان نے 1992 کا کرکٹ ورلڈ کپ جیتا۔ | Translated to English first; then a checkable fact |
| T-654 | یہ حقیقت ہے کہ پاکستان نے 1992 کا کرکٹ ورلڈ کپ جیتا۔ | Translated; an explicit fact frame, then checked |
| T-655 | لاہور پنجاب کا دارالحکومت ہے۔ | Translated to English first; then a checkable fact |
| T-656 | یہ حقیقت ہے کہ لاہور پنجاب کا دارالحکومت ہے۔ | Translated; an explicit fact frame, then checked |
| T-657 | کراچی پاکستان کا سب سے بڑا شہر ہے۔ | Translated to English first; then a checkable fact |
| T-658 | یہ حقیقت ہے کہ کراچی پاکستان کا سب سے بڑا شہر ہے۔ | Translated; an explicit fact frame, then checked |
| T-659 | دریائے نیل افریقہ میں بہتا ہے۔ | Translated to English first; then a checkable fact |
| T-660 | یہ حقیقت ہے کہ دریائے نیل افریقہ میں بہتا ہے۔ | Translated; an explicit fact frame, then checked |
| T-661 | ایمازون جنوبی امریکہ کا دریا ہے۔ | Translated to English first; then a checkable fact |
| T-662 | یہ حقیقت ہے کہ ایمازون جنوبی امریکہ کا دریا ہے۔ | Translated; an explicit fact frame, then checked |
| T-663 | بحر الکاہل سب سے بڑا سمندر ہے۔ | Translated to English first; then a checkable fact |
| T-664 | یہ حقیقت ہے کہ بحر الکاہل سب سے بڑا سمندر ہے۔ | Translated; an explicit fact frame, then checked |
| T-665 | جاپان ایشیا میں واقع ہے۔ | Translated to English first; then a checkable fact |
| T-666 | یہ حقیقت ہے کہ جاپان ایشیا میں واقع ہے۔ | Translated; an explicit fact frame, then checked |
| T-667 | فرانس یورپ میں واقع ہے۔ | Translated to English first; then a checkable fact |
| T-668 | یہ حقیقت ہے کہ فرانس یورپ میں واقع ہے۔ | Translated; an explicit fact frame, then checked |
| T-669 | برلن کی دیوار 1989 میں گری۔ | Translated to English first; then a checkable fact |
| T-670 | یہ حقیقت ہے کہ برلن کی دیوار 1989 میں گری۔ | Translated; an explicit fact frame, then checked |
| T-671 | ٹائٹینک 1912 میں ڈوبا۔ | Translated to English first; then a checkable fact |
| T-672 | یہ حقیقت ہے کہ ٹائٹینک 1912 میں ڈوبا۔ | Translated; an explicit fact frame, then checked |
| T-673 | شیکسپیئر نے ہیملیٹ لکھا۔ | Translated to English first; then a checkable fact |
| T-674 | یہ حقیقت ہے کہ شیکسپیئر نے ہیملیٹ لکھا۔ | Translated; an explicit fact frame, then checked |
| T-675 | سونے کی علامت Au ہے۔ | Translated to English first; then a checkable fact |
| T-676 | یہ حقیقت ہے کہ سونے کی علامت Au ہے۔ | Translated; an explicit fact frame, then checked |
| T-677 | لوہے کی علامت Fe ہے۔ | Translated to English first; then a checkable fact |
| T-678 | یہ حقیقت ہے کہ لوہے کی علامت Fe ہے۔ | Translated; an explicit fact frame, then checked |
| T-679 | پانی کا کیمیائی فارمولا H2O ہے۔ | Translated to English first; then a checkable fact |
| T-680 | یہ حقیقت ہے کہ پانی کا کیمیائی فارمولا H2O ہے۔ | Translated; an explicit fact frame, then checked |
| T-681 | روشنی کی رفتار تقریباً 300,000 کلومیٹر فی سیکنڈ ہے۔ | Translated to English first; then a checkable fact |
| T-682 | یہ حقیقت ہے کہ روشنی کی رفتار تقریباً 300,000 کلومیٹر فی سیکنڈ ہے۔ | Translated; an explicit fact frame, then checked |
| T-683 | زمین کا ایک چکر 24 گھنٹے میں مکمل ہوتا ہے۔ | Translated to English first; then a checkable fact |
| T-684 | یہ حقیقت ہے کہ زمین کا ایک چکر 24 گھنٹے میں مکمل ہوتا ہے۔ | Translated; an explicit fact frame, then checked |
| T-685 | سال میں 12 مہینے ہوتے ہیں۔ | Translated to English first; then a checkable fact |
| T-686 | یہ حقیقت ہے کہ سال میں 12 مہینے ہوتے ہیں۔ | Translated; an explicit fact frame, then checked |
| T-687 | ہفتے میں سات دن ہوتے ہیں۔ | Translated to English first; then a checkable fact |
| T-688 | یہ حقیقت ہے کہ ہفتے میں سات دن ہوتے ہیں۔ | Translated; an explicit fact frame, then checked |
| T-689 | پاکستان کا قومی پرندہ چکور ہے۔ | Translated to English first; then a checkable fact |
| T-690 | یہ حقیقت ہے کہ پاکستان کا قومی پرندہ چکور ہے۔ | Translated; an explicit fact frame, then checked |
| T-691 | پاکستان کا قومی پھول چنبیلی ہے۔ | Translated to English first; then a checkable fact |
| T-692 | یہ حقیقت ہے کہ پاکستان کا قومی پھول چنبیلی ہے۔ | Translated; an explicit fact frame, then checked |
| T-693 | پاکستان کا قومی درخت دیودار ہے۔ | Translated to English first; then a checkable fact |
| T-694 | یہ حقیقت ہے کہ پاکستان کا قومی درخت دیودار ہے۔ | Translated; an explicit fact frame, then checked |
| T-695 | اسلام آباد 1960 میں دارالحکومت بنا۔ | Translated to English first; then a checkable fact |
| T-696 | یہ حقیقت ہے کہ اسلام آباد 1960 میں دارالحکومت بنا۔ | Translated; an explicit fact frame, then checked |
| T-697 | پنجاب پاکستان کا سب سے زیادہ آبادی والا صوبہ ہے۔ | Translated to English first; then a checkable fact |
| T-698 | یہ حقیقت ہے کہ پنجاب پاکستان کا سب سے زیادہ آبادی والا صوبہ ہے۔ | Translated; an explicit fact frame, then checked |
| T-699 | اقوام متحدہ کا صدر دفتر نیویارک میں ہے۔ | Translated to English first; then a checkable fact |
| T-700 | یہ حقیقت ہے کہ اقوام متحدہ کا صدر دفتر نیویارک میں ہے۔ | Translated; an explicit fact frame, then checked |

## Urdu opinions (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-701 | یہ فلم بہت بورنگ ہے۔ | Translated to English first; then Opinion (skipped) |
| T-702 | میرے خیال میں، یہ فلم بہت بورنگ ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-703 | یہ کھانا بہت مزیدار ہے۔ | Translated to English first; then Opinion (skipped) |
| T-704 | میرے خیال میں، یہ کھانا بہت مزیدار ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-705 | یہ ریستوران بہترین ہے۔ | Translated to English first; then Opinion (skipped) |
| T-706 | میرے خیال میں، یہ ریستوران بہترین ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-707 | یہ جگہ بہت خوبصورت ہے۔ | Translated to English first; then Opinion (skipped) |
| T-708 | میرے خیال میں، یہ جگہ بہت خوبصورت ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-709 | وہ آدمی بہت برا ہے۔ | Translated to English first; then Opinion (skipped) |
| T-710 | میرے خیال میں، وہ آدمی بہت برا ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-711 | یہ کتاب بہت دلچسپ ہے۔ | Translated to English first; then Opinion (skipped) |
| T-712 | میرے خیال میں، یہ کتاب بہت دلچسپ ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-713 | یہ موبائل بہت مہنگا ہے۔ | Translated to English first; then Opinion (skipped) |
| T-714 | میرے خیال میں، یہ موبائل بہت مہنگا ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-715 | یہ سروس بہت خراب ہے۔ | Translated to English first; then Opinion (skipped) |
| T-716 | میرے خیال میں، یہ سروس بہت خراب ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-717 | یہ ٹیم بہت کمزور ہے۔ | Translated to English first; then Opinion (skipped) |
| T-718 | میرے خیال میں، یہ ٹیم بہت کمزور ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-719 | یہ تقریر بہت شاندار تھی۔ | Translated to English first; then Opinion (skipped) |
| T-720 | میرے خیال میں، یہ تقریر بہت شاندار تھی۔ | Translated; hedge detected, the statement stays an Opinion |
| T-721 | یہ جوتے بہت آرام دہ ہیں۔ | Translated to English first; then Opinion (skipped) |
| T-722 | میرے خیال میں، یہ جوتے بہت آرام دہ ہیں۔ | Translated; hedge detected, the statement stays an Opinion |
| T-723 | یہ گاڑی بہت تیز ہے۔ | Translated to English first; then Opinion (skipped) |
| T-724 | میرے خیال میں، یہ گاڑی بہت تیز ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-725 | یہ امتحان بہت مشکل تھا۔ | Translated to English first; then Opinion (skipped) |
| T-726 | میرے خیال میں، یہ امتحان بہت مشکل تھا۔ | Translated; hedge detected, the statement stays an Opinion |
| T-727 | یہ گانا بہت پیارا ہے۔ | Translated to English first; then Opinion (skipped) |
| T-728 | میرے خیال میں، یہ گانا بہت پیارا ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-729 | یہ ڈرامہ بہت بورنگ ہے۔ | Translated to English first; then Opinion (skipped) |
| T-730 | میرے خیال میں، یہ ڈرامہ بہت بورنگ ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-731 | یہ ہوٹل بہت گندا ہے۔ | Translated to English first; then Opinion (skipped) |
| T-732 | میرے خیال میں، یہ ہوٹل بہت گندا ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-733 | یہ منصوبہ بہت خطرناک ہے۔ | Translated to English first; then Opinion (skipped) |
| T-734 | میرے خیال میں، یہ منصوبہ بہت خطرناک ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-735 | یہ لباس بہت پرانا ہے۔ | Translated to English first; then Opinion (skipped) |
| T-736 | میرے خیال میں، یہ لباس بہت پرانا ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-737 | یہ ویب سائٹ بہت سست ہے۔ | Translated to English first; then Opinion (skipped) |
| T-738 | میرے خیال میں، یہ ویب سائٹ بہت سست ہے۔ | Translated; hedge detected, the statement stays an Opinion |
| T-739 | یہ خیال بہت احمقانہ ہے۔ | Translated to English first; then Opinion (skipped) |
| T-740 | میرے خیال میں، یہ خیال بہت احمقانہ ہے۔ | Translated; hedge detected, the statement stays an Opinion |

## Urdu questions (30 cases)

| ID | Input | Expected |
|---|---|---|
| T-741 | کیا پاکستان کا دارالحکومت اسلام آباد ہے؟ | Translated to English first; then question (skipped) |
| T-742 | کیا یہ درست ہے کہ کیا پاکستان کا دارالحکومت اسلام آباد ہے؟ | Translated; question, then skipped |
| T-743 | کیا فرانس کا دارالحکومت پیرس ہے؟ | Translated to English first; then question (skipped) |
| T-744 | کیا یہ درست ہے کہ کیا فرانس کا دارالحکومت پیرس ہے؟ | Translated; question, then skipped |
| T-745 | کیا جاپان کا دارالحکومت ٹوکیو ہے؟ | Translated to English first; then question (skipped) |
| T-746 | کیا یہ درست ہے کہ کیا جاپان کا دارالحکومت ٹوکیو ہے؟ | Translated; question, then skipped |
| T-747 | کیا زمین سورج کے گرد گھومتی ہے؟ | Translated to English first; then question (skipped) |
| T-748 | کیا یہ درست ہے کہ کیا زمین سورج کے گرد گھومتی ہے؟ | Translated; question, then skipped |
| T-749 | کیا پانی 100 ڈگری پر ابلتا ہے؟ | Translated to English first; then question (skipped) |
| T-750 | کیا یہ درست ہے کہ کیا پانی 100 ڈگری پر ابلتا ہے؟ | Translated; question, then skipped |
| T-751 | کیا ماؤنٹ ایورسٹ دنیا کی بلند ترین چوٹی ہے؟ | Translated to English first; then question (skipped) |
| T-752 | کیا یہ درست ہے کہ کیا ماؤنٹ ایورسٹ دنیا کی بلند ترین چوٹی ہے؟ | Translated; question, then skipped |
| T-753 | کیا پاکستان نے 1992 کا ورلڈ کپ جیتا؟ | Translated to English first; then question (skipped) |
| T-754 | کیا یہ درست ہے کہ کیا پاکستان نے 1992 کا ورلڈ کپ جیتا؟ | Translated; question, then skipped |
| T-755 | کیا کراچی پاکستان کا سب سے بڑا شہر ہے؟ | Translated to English first; then question (skipped) |
| T-756 | کیا یہ درست ہے کہ کیا کراچی پاکستان کا سب سے بڑا شہر ہے؟ | Translated; question, then skipped |
| T-757 | کیا دریائے نیل افریقہ میں ہے؟ | Translated to English first; then question (skipped) |
| T-758 | کیا یہ درست ہے کہ کیا دریائے نیل افریقہ میں ہے؟ | Translated; question, then skipped |
| T-759 | کیا سورج ایک ستارہ ہے؟ | Translated to English first; then question (skipped) |
| T-760 | کیا یہ درست ہے کہ کیا سورج ایک ستارہ ہے؟ | Translated; question, then skipped |
| T-761 | کیا انسان کے جسم میں 206 ہڈیاں ہیں؟ | Translated to English first; then question (skipped) |
| T-762 | کیا یہ درست ہے کہ کیا انسان کے جسم میں 206 ہڈیاں ہیں؟ | Translated; question, then skipped |
| T-763 | کیا برلن کی دیوار 1989 میں گری؟ | Translated to English first; then question (skipped) |
| T-764 | کیا یہ درست ہے کہ کیا برلن کی دیوار 1989 میں گری؟ | Translated; question, then skipped |
| T-765 | کیا ٹائٹینک 1912 میں ڈوبا؟ | Translated to English first; then question (skipped) |
| T-766 | کیا یہ درست ہے کہ کیا ٹائٹینک 1912 میں ڈوبا؟ | Translated; question, then skipped |
| T-767 | کیا شیکسپیئر نے ہیملیٹ لکھا؟ | Translated to English first; then question (skipped) |
| T-768 | کیا یہ درست ہے کہ کیا شیکسپیئر نے ہیملیٹ لکھا؟ | Translated; question, then skipped |
| T-769 | کیا جاپان ایشیا میں ہے؟ | Translated to English first; then question (skipped) |
| T-770 | کیا یہ درست ہے کہ کیا جاپان ایشیا میں ہے؟ | Translated; question, then skipped |

## Urdu numbers (30 cases)

| ID | Input | Expected |
|---|---|---|
| T-771 | پاکستان کی آبادی تقریباً 24 کروڑ ہے۔ | Translated to English first; then a checkable fact |
| T-772 | اعداد و شمار کے مطابق، پاکستان کی آبادی تقریباً 24 کروڑ ہے۔ | Translated; attributed number claim, then checked |
| T-773 | بھارت کی آبادی 140 کروڑ سے زیادہ ہے۔ | Translated to English first; then a checkable fact |
| T-774 | اعداد و شمار کے مطابق، بھارت کی آبادی 140 کروڑ سے زیادہ ہے۔ | Translated; attributed number claim, then checked |
| T-775 | پاکستان کے چار صوبے ہیں۔ | Translated to English first; then a checkable fact |
| T-776 | اعداد و شمار کے مطابق، پاکستان کے چار صوبے ہیں۔ | Translated; attributed number claim, then checked |
| T-777 | کرکٹ ٹیم میں 11 کھلاڑی ہوتے ہیں۔ | Translated to English first; then a checkable fact |
| T-778 | اعداد و شمار کے مطابق، کرکٹ ٹیم میں 11 کھلاڑی ہوتے ہیں۔ | Translated; attributed number claim, then checked |
| T-779 | بالغ انسان کے جسم میں 206 ہڈیاں ہوتی ہیں۔ | Translated to English first; then a checkable fact |
| T-780 | اعداد و شمار کے مطابق، بالغ انسان کے جسم میں 206 ہڈیاں ہوتی ہیں۔ | Translated; attributed number claim, then checked |
| T-781 | پانی 0 ڈگری پر جمتا ہے۔ | Translated to English first; then a checkable fact |
| T-782 | اعداد و شمار کے مطابق، پانی 0 ڈگری پر جمتا ہے۔ | Translated; attributed number claim, then checked |
| T-783 | پانی 100 ڈگری پر ابلتا ہے۔ | Translated to English first; then a checkable fact |
| T-784 | اعداد و شمار کے مطابق، پانی 100 ڈگری پر ابلتا ہے۔ | Translated; attributed number claim, then checked |
| T-785 | روشنی ایک سیکنڈ میں تقریباً 300,000 کلومیٹر سفر کرتی ہے۔ | Translated to English first; then a checkable fact |
| T-786 | اعداد و شمار کے مطابق، روشنی ایک سیکنڈ میں تقریباً 300,000 کلومیٹر سفر کرتی ہے۔ | Translated; attributed number claim, then checked |
| T-787 | زمین کی عمر تقریباً 4.5 ارب سال ہے۔ | Translated to English first; then a checkable fact |
| T-788 | اعداد و شمار کے مطابق، زمین کی عمر تقریباً 4.5 ارب سال ہے۔ | Translated; attributed number claim, then checked |
| T-789 | ماؤنٹ ایورسٹ کی بلندی 8,849 میٹر ہے۔ | Translated to English first; then a checkable fact |
| T-790 | اعداد و شمار کے مطابق، ماؤنٹ ایورسٹ کی بلندی 8,849 میٹر ہے۔ | Translated; attributed number claim, then checked |
| T-791 | کے ٹو کی بلندی 8,611 میٹر ہے۔ | Translated to English first; then a checkable fact |
| T-792 | اعداد و شمار کے مطابق، کے ٹو کی بلندی 8,611 میٹر ہے۔ | Translated; attributed number claim, then checked |
| T-793 | اسلام آباد 1960 میں دارالحکومت قرار پایا۔ | Translated to English first; then a checkable fact |
| T-794 | اعداد و شمار کے مطابق، اسلام آباد 1960 میں دارالحکومت قرار پایا۔ | Translated; attributed number claim, then checked |
| T-795 | پاکستان نے 1992 میں ورلڈ کپ جیتا۔ | Translated to English first; then a checkable fact |
| T-796 | اعداد و شمار کے مطابق، پاکستان نے 1992 میں ورلڈ کپ جیتا۔ | Translated; attributed number claim, then checked |
| T-797 | اقوام متحدہ 1945 میں قائم ہوئی۔ | Translated to English first; then a checkable fact |
| T-798 | اعداد و شمار کے مطابق، اقوام متحدہ 1945 میں قائم ہوئی۔ | Translated; attributed number claim, then checked |
| T-799 | ایک کلومیٹر میں 1,000 میٹر ہوتے ہیں۔ | Translated to English first; then a checkable fact |
| T-800 | اعداد و شمار کے مطابق، ایک کلومیٹر میں 1,000 میٹر ہوتے ہیں۔ | Translated; attributed number claim, then checked |

## Roman Urdu (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-801 | pakistan ka darulhukumat islamabad hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-802 | I think pakistan ka darulhukumat islamabad hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-803 | france ka darulhukumat paris hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-804 | I think france ka darulhukumat paris hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-805 | japan ka darulhukumat tokyo hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-806 | I think japan ka darulhukumat tokyo hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-807 | duniya ki sab se oonchi choti mount everest hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-808 | I think duniya ki sab se oonchi choti mount everest hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-809 | pani 100 degree par ubalta hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-810 | I think pani 100 degree par ubalta hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-811 | zameen sooraj ke gird ghoomti hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-812 | I think zameen sooraj ke gird ghoomti hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-813 | pakistan ne 1992 ka world cup jeeta. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-814 | I think pakistan ne 1992 ka world cup jeeta. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-815 | karachi pakistan ka sab se bara shehar hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-816 | I think karachi pakistan ka sab se bara shehar hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-817 | nile africa mein behta hai. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-818 | I think nile africa mein behta hai. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-819 | pakistan 1947 mein azad hua. | Known gap: Roman Urdu is not script-detected, so it takes the English path; checkable only if the English claim survives |
| T-820 | I think pakistan 1947 mein azad hua. | Known gap: English hedge around Roman Urdu; checked only if the English claim survives |
| T-821 | yeh restaurant bohat acha hai. | Known gap: handled as English; an Opinion is expected after translation |
| T-822 | I think yeh restaurant bohat acha hai. | Known gap: English hedge around Roman Urdu; an Opinion is expected |
| T-823 | yeh film bohat boring hai. | Known gap: handled as English; an Opinion is expected after translation |
| T-824 | I think yeh film bohat boring hai. | Known gap: English hedge around Roman Urdu; an Opinion is expected |
| T-825 | yeh khana bohat mazedar hai. | Known gap: handled as English; an Opinion is expected after translation |
| T-826 | I think yeh khana bohat mazedar hai. | Known gap: English hedge around Roman Urdu; an Opinion is expected |
| T-827 | yeh service bohat kharab hai. | Known gap: handled as English; an Opinion is expected after translation |
| T-828 | I think yeh service bohat kharab hai. | Known gap: English hedge around Roman Urdu; an Opinion is expected |
| T-829 | yeh kitab bohat dilchasp hai. | Known gap: handled as English; an Opinion is expected after translation |
| T-830 | I think yeh kitab bohat dilchasp hai. | Known gap: English hedge around Roman Urdu; an Opinion is expected |
| T-831 | kya paris france mein hai? | Question (skipped); Roman Urdu takes the English path |
| T-832 | Kya yeh sach hai ke paris france mein hai? | Question (skipped); Roman Urdu takes the English path |
| T-833 | kya pakistan ka darulhukumat islamabad hai? | Question (skipped); Roman Urdu takes the English path |
| T-834 | Kya yeh sach hai ke pakistan ka darulhukumat islamabad hai? | Question (skipped); Roman Urdu takes the English path |
| T-835 | kya pani 100 degree par ubalta hai? | Question (skipped); Roman Urdu takes the English path |
| T-836 | Kya yeh sach hai ke pani 100 degree par ubalta hai? | Question (skipped); Roman Urdu takes the English path |
| T-837 | kya karachi pakistan ka sab se bara shehar hai? | Question (skipped); Roman Urdu takes the English path |
| T-838 | Kya yeh sach hai ke karachi pakistan ka sab se bara shehar hai? | Question (skipped); Roman Urdu takes the English path |
| T-839 | kya pakistan ne 1992 ka world cup jeeta? | Question (skipped); Roman Urdu takes the English path |
| T-840 | Kya yeh sach hai ke pakistan ne 1992 ka world cup jeeta? | Question (skipped); Roman Urdu takes the English path |

## Mixed Urdu-English (40 cases)

| ID | Input | Expected |
|---|---|---|
| T-841 | Pakistan ka capital Islamabad hai. | Mixed input; checkable fact |
| T-842 | Islamabad is Pakistan ka darulhukumat. | Mixed input; checkable fact |
| T-843 | میں think karta hoon ke Paris France mein hai. | Mixed input; hedge stripped, fact checked |
| T-844 | یہ movie bohat boring thi. | Mixed input; Opinion (skipped) |
| T-845 | The capital of Pakistan is Islamabad، اور یہ 1960 mein bana. | Mixed input; two facts checked |
| T-846 | COVID-19 vaccine se infertility hoti hai? | Mixed input; question (skipped) |
| T-847 | پاکستان نے 1992 ka World Cup jeeta. | Mixed input; checkable fact |
| T-848 | Karachi was the capital of Pakistan، لیکن ab Islamabad hai. | Mixed input; past and present claims checked, tense note expected |
| T-849 | I think فرانس کا دارالحکومت پیرس ہے. | Mixed input; hedge stripped, fact checked |
| T-850 | یہ restaurant best hai in the city. | Mixed input; Opinion (skipped) |
| T-851 | Did Pakistan win 1992 ka World Cup? | Mixed input; question (skipped) |
| T-852 | پانی 100 ڈگری پر boil hota hai. | Mixed input; checkable fact |
| T-853 | چاند Earth کے گرد گھومتا ہے. | Mixed input; checkable fact |
| T-854 | My opinion mein yeh film boring hai. | Mixed input; Opinion (skipped) |
| T-855 | برلن کی دیوار 1989 mein giri. | Mixed input; checkable fact |
| T-856 | Is Paris France mein hai? | Mixed input; question (skipped) |
| T-857 | Pakistan mein four provinces hain. | Mixed input; checkable fact |
| T-858 | یہ service bohat kharab hai, I agree. | Mixed input; Opinion (skipped) |
| T-859 | Shakespeare ne Hamlet likha. | Mixed input; checkable fact |
| T-860 | The rupee Pakistan ki currency hai. | Mixed input; checkable fact |
| T-861 | Pakistan ki abadi 24 crore hai. | Mixed input; checkable fact |
| T-862 | Karachi Pakistan ka sab se bara shehar hai, I think. | Mixed input; probe: a trailing "I think" is not a recognized opener, so the subjectivity result decides |
| T-863 | کیا پاکستان ne 1992 World Cup jeeta? | Mixed input; question (skipped) |
| T-864 | The Earth سورج کے گرد گھومتی ہے. | Mixed input; checkable fact |
| T-865 | فرانس Europe mein hai. | Mixed input; checkable fact |
| T-866 | In my opinion, یہ restaurant بہترین ہے. | Mixed input; hedge detected, Opinion (skipped) |
| T-867 | پانی 100 degrees par ubalta hai. | Mixed input; checkable fact |
| T-868 | The Berlin Wall 1989 mein giri. | Mixed input; checkable fact |
| T-869 | جاپان Asia mein واقع ہے. | Mixed input; checkable fact |
| T-870 | Did the Berlin Wall 1989 mein fall hui? | Mixed input; question (skipped) |
| T-871 | یہ kitab bohat interesting hai. | Mixed input; Opinion (skipped) |
| T-872 | The human body mein 206 bones hain. | Mixed input; checkable fact |
| T-873 | Islamabad 1960 mein capital bana. | Mixed input; checkable fact |
| T-874 | I believe Pakistan ne 1992 ka World Cup jeeta. | Mixed input; hedge stripped, fact checked |
| T-875 | کیا یہ درست ہے کہ Paris France mein hai? | Mixed input; question (skipped) |
| T-876 | The Nile Africa mein behta hai. | Mixed input; checkable fact |
| T-877 | یہ film terrible hai. | Mixed input; Opinion (skipped) |
| T-878 | COVID-19 2020 mein pandemic bana. | Mixed input; checkable fact |
| T-879 | Shakespeare ne Hamlet likhi. | Mixed input; checkable fact (different spelling) |
| T-880 | The capital of Japan Tokyo hai. | Mixed input; checkable fact |

## Edge cases (50 cases)

| ID | Input | Expected |
|---|---|---|
| T-881 | [empty string] | Rejected: empty input (no analysis) |
| T-882 | [spaces only] | Rejected: whitespace-only input |
| T-883 | [newline only] | Rejected: newline-only input |
| T-884 | ... | Not checkable: no content words |
| T-885 | ?! | Not checkable: question/punctuation only |
| T-886 | ???? | Not checkable: question (repeated punctuation normalized) |
| T-887 | 😀😀😀 | Not checkable: emoji only, no claim |
| T-888 | https://example.com/paris | Not checkable: URL only, no claim |
| T-889 | user@example.com | Not checkable: email only, no claim |
| T-890 | #FactCheck | Not checkable: hashtag only |
| T-891 | @syedairhakazmi | Not checkable: mention only |
| T-892 | Paris | Not checkable: fragment (fewer than 3 words) |
| T-893 | A | Not checkable: fragment |
| T-894 | PARIS IS IN FRANCE | Checkable fact (uppercase normalized) |
| T-895 | Paris is in France!!!! | Checkable fact (repeated punctuation normalized) |
| T-896 | "Paris is in France," he said. | Checkable: quoted claim with attribution |
| T-897 | &lt;b&gt;Paris&lt;/b&gt; is in France. | Probe: markup should be sanitized; the fact is checked once the tags are stripped |
| T-898 | &lt;script&gt;alert(1)&lt;/script&gt; | Security: rendered as text only; not checkable |
| T-899 | '; DROP TABLE claims;-- | Security: stored and processed as text; not checkable |
| T-900 | 2+2=4 | Not checkable as written (no verb); "Two plus two equals four." is checkable |
| T-901 | Two plus two equals four. | Checkable fact |
| T-902 | 100% guaranteed | Not checkable: fragment/subjective slogan |
| T-903 | 10:30 PM | Not checkable: time only |
| T-904 | 12/05/2026 | Not checkable: date only |
| T-905 | $100 | Not checkable: amount only |
| T-906 | +92 300 1234567 | Not checkable: phone number only |
| T-907 | Breaking: Paris is in France | Checkable fact (news prefix) |
| T-908 | BREAKING: PARIS IS IN FRANCE | Checkable fact (all caps plus prefix) |
| T-909 | According to reports, the capital of France is Paris. | Checkable: attributed claim; the inner fact is verified |
| T-910 | People say that the Moon is made of cheese. | Checkable: rumor claim |
| T-911 | Fact check: Islamabad is the capital of Pakistan. | Checkable fact (label prefix) |
| T-912 | Forwarded many times: drink lemon water to cure cancer. | Checkable: health misinformation claim |
| T-913 | Please verify: Paris is in France. | Not checkable: imperative opener ("please ") by the current rule |
| T-914 | Check this: the Earth is flat. | Not checkable: imperative opener ("check ") |
| T-915 | "Paris is in France" — BBC, 2020 | Checkable: citation suffix |
| T-916 | Paris is in France (source: Wikipedia) | Checkable: source in brackets |
| T-917 | I think Paris is in France? | Not checkable: question takes precedence over the hedge |
| T-918 | I think. | Not checkable: Opinion (hedge with no fact) |
| T-919 | In my opinion, | Not checkable: Opinion (hedge with no fact) |
| T-920 | What a beautiful day! | Not checkable: Opinion (exclamation) |
| T-921 | How fantastic that goal was! | Not checkable: Opinion (subjective) |
| T-922 | 😀 Paris is in France 😀 | Checkable fact (emoji ignored) |
| T-923 | Paris is in France. #fakenews | Checkable fact; the trailing hashtag does not block it |
| T-924 | @BBC: Paris is in France. | Checkable fact with mention prefix |
| T-925 | Visit Paris to see the Eiffel Tower. | Not checkable: imperative |
| T-926 | Buy this cure now! | Not checkable: imperative/exclamation |
| T-927 | Water boils at 100°C. | Checkable fact (degree symbol) |
| T-928 | ５Ｇ causes COVID-19. | Probe: fullwidth characters; checkable after normalization |
| T-929 | CO₂ is a greenhouse gas. | Checkable fact (subscript digit) |
| T-930 | Paris is in France\nParis is in Japan | Two claims, both checked (newline split; \n in this row means a newline) |

## Long Urdu paragraphs (20 cases)

| ID | Input | Expected |
|---|---|---|
| T-931 | پاکستان کا دارالحکومت اسلام آباد ہے۔ میرے خیال میں، یہ فلم بہت بورنگ ہے۔ کیا پاکستان کا دارالحکومت اسلام آباد ہے؟ جاپان کا دارالحکومت ٹوکیو ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-932 | بھارت کا دارالحکومت نئی دہلی ہے۔ یہ کھانا بہت مزیدار ہے۔ کیا پانی 100 ڈگری پر ابلتا ہے؟ سورج ایک ستارہ ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-933 | فرانس کا دارالحکومت پیرس ہے۔ میرے خیال میں، یہ ریستوران بہترین ہے۔ کیا دریائے نیل افریقہ میں ہے؟ لاہور پنجاب کا دارالحکومت ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-934 | جاپان کا دارالحکومت ٹوکیو ہے۔ یہ جگہ بہت خوبصورت ہے۔ کیا ٹائٹینک 1912 میں ڈوبا؟ برلن کی دیوار 1989 میں گری۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-935 | دیوارِ چین چین میں واقع ہے۔ میرے خیال میں، وہ آدمی بہت برا ہے۔ کیا فرانس کا دارالحکومت پیرس ہے؟ زمین کا ایک چکر 24 گھنٹے میں مکمل ہوتا ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-936 | دریائے سندھ پاکستان کا سب سے بڑا دریا ہے۔ یہ کتاب بہت دلچسپ ہے۔ کیا ماؤنٹ ایورسٹ دنیا کی بلند ترین چوٹی ہے؟ پنجاب پاکستان کا سب سے زیادہ آبادی والا صوبہ ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-937 | دنیا کی بلند ترین چوٹی ماؤنٹ ایورسٹ ہے۔ میرے خیال میں، یہ موبائل بہت مہنگا ہے۔ کیا سورج ایک ستارہ ہے؟ دریائے سندھ پاکستان کا سب سے بڑا دریا ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-938 | پانی 100 ڈگری سینٹی گریڈ پر ابلتا ہے۔ یہ سروس بہت خراب ہے۔ کیا شیکسپیئر نے ہیملیٹ لکھا؟ دل کے چار خانے ہوتے ہیں۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-939 | زمین سورج کے گرد گھومتی ہے۔ میرے خیال میں، یہ ٹیم بہت کمزور ہے۔ کیا جاپان کا دارالحکومت ٹوکیو ہے؟ دریائے نیل افریقہ میں بہتا ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-940 | چاند زمین کے گرد گھومتا ہے۔ یہ تقریر بہت شاندار تھی۔ کیا پاکستان نے 1992 کا ورلڈ کپ جیتا؟ شیکسپیئر نے ہیملیٹ لکھا۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-941 | سورج ایک ستارہ ہے۔ میرے خیال میں، یہ جوتے بہت آرام دہ ہیں۔ کیا انسان کے جسم میں 206 ہڈیاں ہیں؟ ہفتے میں سات دن ہوتے ہیں۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-942 | انسان کے جسم میں 206 ہڈیاں ہیں۔ یہ گاڑی بہت تیز ہے۔ کیا جاپان ایشیا میں ہے؟ پاکستان کا دارالحکومت اسلام آباد ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-943 | دل کے چار خانے ہوتے ہیں۔ میرے خیال میں، یہ امتحان بہت مشکل تھا۔ کیا زمین سورج کے گرد گھومتی ہے؟ پانی 100 ڈگری سینٹی گریڈ پر ابلتا ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-944 | پاکستان 1947 میں آزاد ہوا۔ یہ گانا بہت پیارا ہے۔ کیا کراچی پاکستان کا سب سے بڑا شہر ہے؟ قائداعظم محمد علی جناح پاکستان کے پہلے گورنر جنرل تھے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-945 | قائداعظم محمد علی جناح پاکستان کے پہلے گورنر جنرل تھے۔ میرے خیال میں، یہ ڈرامہ بہت بورنگ ہے۔ کیا برلن کی دیوار 1989 میں گری؟ بحر الکاہل سب سے بڑا سمندر ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-946 | علامہ اقبال نے 1930 میں خطبہ الہ آباد دیا۔ یہ ہوٹل بہت گندا ہے۔ کیا پاکستان کا دارالحکومت اسلام آباد ہے؟ لوہے کی علامت Fe ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-947 | پاکستان نے 1992 کا کرکٹ ورلڈ کپ جیتا۔ میرے خیال میں، یہ منصوبہ بہت خطرناک ہے۔ کیا پانی 100 ڈگری پر ابلتا ہے؟ پاکستان کا قومی پھول چنبیلی ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-948 | لاہور پنجاب کا دارالحکومت ہے۔ یہ لباس بہت پرانا ہے۔ کیا دریائے نیل افریقہ میں ہے؟ فرانس کا دارالحکومت پیرس ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-949 | کراچی پاکستان کا سب سے بڑا شہر ہے۔ میرے خیال میں، یہ ویب سائٹ بہت سست ہے۔ کیا ٹائٹینک 1912 میں ڈوبا؟ چاند زمین کے گرد گھومتا ہے۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |
| T-950 | دریائے نیل افریقہ میں بہتا ہے۔ یہ خیال بہت احمقانہ ہے۔ کیا فرانس کا دارالحکومت پیرس ہے؟ پاکستان نے 1992 کا کرکٹ ورلڈ کپ جیتا۔ | Translated; 2 facts checked, 1 opinion and 1 question skipped |

## Attribution and rumor (30 cases)

| ID | Input | Expected |
|---|---|---|
| T-951 | According to a viral WhatsApp message, lemon water cures cancer. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-952 | Scientists say the Earth is flat. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-953 | A forwarded message claims that garlic prevents COVID-19. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-954 | Reports say the prime minister resigned. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-955 | According to the BBC, the election was postponed. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-956 | A viral video claims the Moon landing was fake. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-957 | Sources say the new vaccine changes your DNA. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-958 | Social media posts claim 5G towers spread the virus. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-959 | An anonymous message says the bank will close tomorrow. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-960 | A study claims chocolate improves memory. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-961 | Rumors say the capital will move to Lahore. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-962 | A leaked document claims taxes will double. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-963 | Local reports say the bridge collapsed. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-964 | A tweet claims the president was arrested. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-965 | According to officials, the school will reopen next week. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-966 | According to ancient texts, the Earth is 6,000 years old. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-967 | A WhatsApp forward says salt water kills the coronavirus. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-968 | The newspaper reported that inflation fell last month. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-969 | A witness said the fire started at noon. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-970 | The ministry announced that schools are closed on Friday. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-971 | Online posts claim the rupee will be replaced by the dollar. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-972 | A blog says the Titanic was sunk on purpose. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-973 | The report claims Pakistan has 10,000 glaciers. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-974 | A Facebook post says the Eiffel Tower is in Italy. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-975 | Messages on social media say the exam was cancelled. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-976 | The article says the vaccine was approved in 2020. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-977 | A user claims that the Sun revolves around the Earth. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-978 | The notice says the office opens at 8 AM. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-979 | A tweet says Karachi got 200 mm of rain. | Checkable: the inner claim is extracted; the verdict comes from the evidence |
| T-980 | An email claims the prize money is one million dollars. | Checkable: the inner claim is extracted; the verdict comes from the evidence |

## Script and Unicode edges (20 cases)

| ID | Input | Expected |
|---|---|---|
| T-981 | پاکستان کی آبادی ٢٤ کروڑ ہے۔ | Translated; checkable after Arabic-Indic digits are normalized |
| T-982 | کیا پاریس فرانس میں ہے? | Translated; question (ASCII ?) |
| T-983 | پاکستان کی آبادی 24 کروڑ ہے۔ | Translated; checkable fact |
| T-984 | پاکِستان کا دارالحکومت اِسلام آباد ہے۔ | Translated; checkable (diacritics) |
| T-985 | پاريس فرانس میں ہے۔ | Probe: Arabic-script spelling; translation quality may vary |
| T-986 | پاکستان کا دارالحکومت اسلام آباد ہے. | Translated; checkable (ASCII full stop) |
| T-987 | ‏پاکستان کا دارالحکومت اسلام آباد ہے۔ | Translated; checkable (right-to-left mark ignored) |
| T-988 | اسلام‍آباد پاکستان کا دارالحکومت ہے۔ | Probe: zero-width joiner inside a word |
| T-989 | پاکستان کا دارالحکومت اسلام آباد ہے 😊 | Translated; checkable (emoji ignored) |
| T-990 | پاکستان کا دارالحکومت اسلام آباد ہے #FactCheck | Translated; checkable (hashtag ignored) |
| T-991 | پاکستان کا دارالحکومت اسلام آباد ہے https://example.com | Translated; checkable (URL ignored) |
| T-992 | पाकिस्तान की राजधानी इस्लामाबाद है। | Known gap: Devanagari is not Urdu script; likely not checkable |
| T-993 | Pakistan ka darulhukumat اسلام آباد hai. | Mixed Roman Urdu and Urdu script; normalized, then checked (probe) |
| T-994 | Ｐａｒｉｓ ｉｓ ｉｎ Ｆｒａｎｃｅ. | Probe: fullwidth Latin; normalization expected |
| T-995 | Paris is in France. | Checkable (non-breaking spaces) |
| T-996 | Paris	is	in	France. | Checkable (tabs) |
| T-997 | Pakistan’s capital is Islamabad. | Checkable (curly apostrophe) |
| T-998 | Paris–the capital of France–is a major city. | Checkable (en dashes) |
| T-999 | H₂O is water. | Checkable fact (subscripts) |
| T-1000 | پاکستان کا دارالحکومت اسلام آباد ہے۔۔۔ | Probe: Urdu ellipsis; checkable after cleanup |
