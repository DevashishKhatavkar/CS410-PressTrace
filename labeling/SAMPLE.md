# Sample of the labeled data (20 pairs)

10 **true-source** pairs (one per release) and 10 **look-alike** pairs (one per article), taken in file order and alternating between Devashish's data and the data collected here. Regenerate with `python -m presstrace_data.report`.

- **Score** = how much the article comes from the release, 0–3 (3 mainly based on it · 2 one significant source · 1 same topic only · 0 unrelated). Continuous: the probability-weighted average over the four levels.
- **Grade** = Jev score rounded. Grade ≥ 2 counts as relevant for Recall/MAP.
- **Found by** = how the pair got into the dataset. True sources come from the original search; look-alikes from same org / same type same week / TF-IDF / BM25 (`rank_bm25`).

| # | Article (outlet) | Release | Found by | Jev | OpenAI | Grade |
|---|---|---|---|---|---|---|
| 1 | Hongli Group Provides Strategic Update on Proposed Advanced Battery C… (finance.yahoo.com) | Hongli Group Provides Strategic Update on Proposed Advanced Battery C… | true source | 3.00 | 3.00 | 3 |
| 2 | XPENG G9L Starts European Trial Production (CleanTechnica) | XPENG G9L Completes First Production Trial in Europe | true source | 2.85 | 2.28 | 3 |
| 3 | SEC committee sets October 27 meeting on IPO modernization, crowdfund… (blockchain.news) | SEC Small Business Advisory Committee to Discuss IPO Modernization an… | true source | 2.16 | 2.08 | 2 |
| 4 | Disney Believe sets sail from Florida in December 2027 (Abcnews.com) | Disney Believe to Debut World's First "Encanto" Musical, All-New "Fro… | true source | 2.99 | 3.00 | 3 |
| 5 | FDA Launches Rare Disease Framework Initiative to Reimagine Drug Deve… (appliedclinicaltrialsonl…) | FDA Launches the Rare Disease Framework Initiative to Develop a Holis… | true source | 2.82 | 2.06 | 3 |
| 6 | Brokers tip these 3 ASX shares to jump 72% to 162% (Motley Fool Australia) | LG Energy Solution Secures Multi-Year Supply of Canadian Spodumene Co… | true source | 1.86 | 1.66 | 2 |
| 7 | ADP National Employment Report Preliminary Estimate for September 26,… (markets.ft.com) | ADP National Employment Report Preliminary Estimate for September 26,… | true source | 3.00 | 3.00 | 3 |
| 8 | IBM Moves to DARPA Quantum Benchmarking Initiative Stage C, Putting I… (Storagereview.com) | IBM Advances to Stage C of DARPA Quantum Benchmarking Initiative | true source | 2.41 | 2.13 | 2 |
| 9 | SEC Proposes Expanding Securities Eligible for Cross Trading by Regis… (jdsupra.com) | SEC Proposes Expanding Securities Eligible for Cross Trading by Regis… | true source | 2.70 | 2.02 | 3 |
| 10 | Duke Energy strikes deal with tech giants to shield North Carolina cu… (Crypto Briefing) | Duke Energy protects customers from data center costs | true source | 2.65 | 2.03 | 3 |
| 11 | Hongli Group Provides Strategic Update on Proposed Advanced Battery C… (finance.yahoo.com) | QuickLogic Secures Six-Figure eFPGA IP Contract for Automotive Indust… | bm25_lib, same_type_week, tfidf | 0.00 | 0.00 | 0 |
| 12 | XPENG G9L Starts European Trial Production (CleanTechnica) | Hyundai Motor Unveils The all-new TUCSON, Its Boldest SUV | bm25_lib, tfidf | 0.01 | 0.00 | 0 |
| 13 | Hongli Group Inc.: Hongli Group Provides Strategic Update on Proposed… (finanznachrichten.de) | XTI Aerospace Announces Completion of Internal Review; On Track to Fi… | bm25_lib, same_type_week, tfidf | 0.01 | 0.00 | 0 |
| 14 | Disney Believe sets sail from Florida in December 2027 (Abcnews.com) | Paws on the Nice List: Petco Unveils "Never Naughty, Always Nice" Hol… | bm25_lib, tfidf | 0.00 | 0.00 | 0 |
| 15 | SEC committee sets October 27 meeting on IPO modernization, crowdfund… (blockchain.news) | SEC Investor Advisory Committee to Host Sept. 10 Meeting | bm25_lib, tfidf | 0.50 | 0.01 | 0 |
| 16 | Disney Believe: 5 just-announced experiences I'm most excited about o… (The Points Guy) | Paws on the Nice List: Petco Unveils "Never Naughty, Always Nice" Hol… | bm25_lib, tfidf | 0.00 | 0.00 | 0 |
| 17 | Newsfile SEC Press Digest: SEC Small Business Advisory Committee to D… (finanznachrichten.de) | SEC Investor Advisory Committee to Host Sept. 10 Meeting | bm25_lib, tfidf | 0.45 | 0.00 | 0 |
| 18 | Disney Cruise Line Just Dropped 5 HUGE Announcements (disneyfoodblog.com) | Paws on the Nice List: Petco Unveils "Never Naughty, Always Nice" Hol… | bm25_lib, tfidf | 0.00 | 0.00 | 0 |
| 19 | FDA Launches Rare Disease Framework Initiative to Reimagine Drug Deve… (appliedclinicaltrialsonl…) | FDA Seeks Public Input to Advance Development of Botanical Drug Produ… | bm25_lib, tfidf | 0.47 | 0.00 | 0 |
| 20 | JUST ANNOUNCED: ‘Tangled’ and ‘Encanto’ Stage Shows Coming to the Dis… (disneyfoodblog.com) | SCHOLASTIC CELEBRATES A DECADE OF DAV PILKEY'S DOG MAN, ONE OF THE BE… | tfidf | 0.00 | 0.00 | 0 |

## Paragraph labels for the true-source pairs

First 8 paragraphs of each article. `copied` = verbatim or near-verbatim from the release, `paraphrased` = same facts reworded, `original` = not in the release.

<details><summary><b>#1</b> Hongli Group Provides Strategic Update on Proposed Advanced Battery Collaborati…: 7 copied · 0 paraphrased · 0 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | Xell Energy completes product development and customer evaluation of ultra-high-energy-density 420 Wh/kg battery packs | copied | copied |
| 1 | WEIFANG, China, Oct. 13, 2026 /PRNewswire/ -- Hongli Group Inc. (the "Company") (Nasdaq: HLP), a cold roll-formed steel profile manufacturer advancing its stra… | copied | copied |
| 2 | According to information provided by Xell Energy, following customer testing and evaluation, Xell Energy has achieved initial design wins with commercial drone… | copied | copied |
| 3 | Xell Energy's battery solutions are designed for applications where energy density, weight, and operational performance are critical. Xell Energy believes its … | copied | copied |
| 4 | "The completion of customer evaluations and achievement of design wins demonstrate meaningful market validation of Xell Energy's technology," said Michael Zhan… | copied | copied |
| 5 | Building upon its foundational technology platform, Xell Energy remains focused on commercializing advanced battery cells and battery-pack solutions for drones… | copied | copied |
| 6 | Hongli Group Inc. is a Cayman Islands holding company, and through a series of contractual arrangements, consolidates the financial results of Shandong Hongli … | copied | copied |

</details>

<details><summary><b>#2</b> XPENG G9L Starts European Trial Production: 2 copied · 7 paraphrased · 9 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | XPENG G9L Starts European Trial Production | paraphrased | original |
| 1 | Support CleanTechnica's work through a Substack subscription, on Patreon, or on Stripe. Help us produce all of the high-quality, original content we publish we… | original | original |
| 2 | Yesterday, the first XPENG G9L rolled off the trial production line in Graz, Austria, headed for the European market. | paraphrased | copied |
| 3 | The G9L will be the fourth XPENG model produced at the European plant. The G6, G9 and P7+ are currently assembled at factory, run by Magna. The same Austrian p… | original | paraphrased |
| 4 | As Zhang Li, Vice President of Global Manufacturing at XPENG puts it: | copied | original |
| 5 | The latest production milestone represents an important step in our journey from entering Europe to building for Europe. By combining global vehicle developmen… | copied | copied |
| 6 | That emphasis on global development and local manufacturing, combined with the Magna connection, raises other possibilities. Magna is a Canadian company. I cou… | original | original |
| 7 | XPENG emphasizes that the G9L is being developed as a global vehicle from the start, with plans to launch in 64 countries and regions. This includes markets li… | paraphrased | paraphrased |
| … | 10 more paragraphs | | |

</details>

<details><summary><b>#3</b> SEC committee sets October 27 meeting on IPO modernization, crowdfunding: 0 copied · 1 paraphrased · 3 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | The Securities and Exchange Commission’s Small Business Capital Formation Advisory Committee said it will meet on Tuesday, October 27, 2026, at 10 a.m. to cont… | paraphrased | paraphrased |
| 1 | In the SEC’s notice, the committee said the meeting will continue its work on IPO modernization and explore potential policy issues. The committee is advisory … | original | original |
| 2 | The October 27 session follows earlier SEC committee activity on the same theme. A SEC notice dated September 25, 2026, also scheduled a meeting for October 27… | original | original |
| 3 | According to the background material, the SEC committee page listed August 6, 2026, as the most recent completed meeting as of October 14, 2026, while the sepa… | original | original |

</details>

<details><summary><b>#4</b> Disney Believe sets sail from Florida in December 2027: 1 copied · 10 paraphrased · 1 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | Disney Believe cruise ship will feature 1st 'Encanto' musical | paraphrased | original |
| 1 | Disney Believe will feature the first-ever "Encanto" musical show when it sets sail from Fort Lauderdale, Florida, next year, Disney announced on Wednesday. | paraphrased | paraphrased |
| 2 | The brand new Disney Cruise Line ship will embark on its maiden voyage on Dec. 18, 2027, from Port Everglades and sail to the Bahamas and Western Caribbean des… | paraphrased | paraphrased |
| 3 | When guests and families step aboard, they'll be greeted with a "Moana"-themed Grand Hall, complete with a statue of Moana and her pals Pua and Heihei. The "Mo… | paraphrased | paraphrased |
| 4 | "Encanto" will be the Believe's centerpiece stage show, following Mirabel on her quest to save her family their beloved home and incorporate Lin-Manuel Miranda… | paraphrased | paraphrased |
| 5 | Gazelle, a live show hub inspired by the "Zootopia" movies, will offer guests another new option that will highlight adults-only entertainment at night. Famili… | paraphrased | paraphrased |
| 6 | Like with other Disney cruise ships, the Believe offers a full suite of children's clubs and spaces, from Disney's Oceaneer Club and It's a Small World Nursery… | paraphrased | paraphrased |
| 7 | The Disney Believe will also feature a new "Frozen"-inspired family dining venue called Oaken's Table. Foodies can also enjoy a Sea Notes piano lounge inspired… | paraphrased | paraphrased |
| … | 4 more paragraphs | | |

</details>

<details><summary><b>#5</b> FDA Launches Rare Disease Framework Initiative to Reimagine Drug Development fo…: 5 copied · 6 paraphrased · 7 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | “Patients and families living with rare diseases have few or no approved treatment options, and the burden of uncertainty can extend across every part of their… | copied | copied |
| 1 | FDA Launches Rare Disease Framework Initiative to Reimagine Drug Development for Small Patient Populations | paraphrased | original |
| 2 | A new white paper and public engagement process outline the FDA’s commitment to building fit-for-purpose evidentiary standards, stronger patient voice integrat… | paraphrased | paraphrased |
| 3 | The FDA has announced the Rare Disease Framework Initiative, a broad effort to build a new regulatory approach tailored specifically to the challenges of devel… | paraphrased | paraphrased |
| 4 | The initiative, led by the FDA’s Rare Disease Innovation Hub, is accompanied by a white paper released today and will begin with a public meeting at the FDA’s … | paraphrased | copied |
| 5 | The scale of the problem the initiative is designed to address is significant. Approximately 30 million Americans, roughly one in ten, live with a rare disease… | original | original |
| 6 | The absence of approved therapies is not a neutral baseline: research cited in the white paper found that lacking an approved treatment is independently associ… | original | original |
| 7 | “Patients and families living with rare diseases have few or no approved treatment options, and the burden of uncertainty can extend across every part of their… | copied | copied |
| … | 10 more paragraphs | | |

</details>

<details><summary><b>#6</b> Brokers tip these 3 ASX shares to jump 72% to 162%: 0 copied · 2 paraphrased · 17 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | ASX shares slumped lower on Thursday thanks to a sell-off across the banks, materials, and mining sectors, driven by falling commodity prices and ongoing infla… | original | original |
| 1 | But when the market looks wobbly, it's best to pinpoint which shares could be among the best performers going forward. | original | original |
| 2 | Here are three of them, and they're tipped to return up to 162% over the next 12 months. | original | original |
| 3 | Zip shares closed around 2% lower on Thursday afternoon at $2.08 per share. The decline means the shares are now down around 38% year to date. | original | original |
| 4 | There hasn't been any price-sensitive news out of the buy now, pay later provider over the past month or so to explain the latest decline. It's likely the sell… | original | original |
| 5 | Zip said that for FY27, Zip is targeting a cash EBTDA of $340 million, up another 26%, which is lower than what the company achieved for FY27. | original | original |
| 6 | There has also been another rotation away from high-growth tech shares like Zip recently, as inflation and interest rate fears bubble back to the surface. | original | original |
| 7 | But the experts are still very positive that the company can turn things around. According to Market Index data, all brokers have a strong buy rating on the AS… | original | original |
| … | 11 more paragraphs | | |

</details>

<details><summary><b>#7</b> ADP National Employment Report Preliminary Estimate for September 26, 2026: 12 copied · 0 paraphrased · 1 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | ADP National Employment Report Preliminary Estimate for September 26, 2026 | copied | copied |
| 1 | , Oct. 13, 2026 /PRNewswire/ -- For the four weeks ending September 26, 2026, U.S. private employers added an average of 24,750 jobs per week, according to the… | copied | copied |
| 2 | After five straight weeks of strengthening, hiring slowed. These numbers are preliminary and could change as new data is added. | copied | copied |
| 3 | The NER Pulse is an estimate of the week-over-week change in employment based on a four-week moving average. These estimates are based on ADP's finely tuned, h… | copied | copied |
| 4 | The NER Pulse, including 12 weeks of historical data, publishes every Tuesday at 8:15 a.m. ET, except weeks when ADP Research publishes the monthly National Em… | copied | copied |
| 5 | The next NER Pulse will be released October 20, 2026. For upcoming release dates please refer to the calendar on the NER website. | copied | copied |
| 6 | The ADP National Employment Report and the NER Pulse are produced by ADP Research in collaboration with the Stanford Digital Economy Lab. | copied | copied |
| 7 | The mission of ADP Research is to make the future of work more productive through data-driven discovery. Companies, workers, and policy makers rely on our fine… | copied | copied |
| … | 5 more paragraphs | | |

</details>

<details><summary><b>#8</b> IBM Moves to DARPA Quantum Benchmarking Initiative Stage C, Putting Its Starlin…: 1 copied · 2 paraphrased · 6 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | IBM has announced that DARPA has selected it for Stage C, the third phase of the Quantum Benchmarking Initiative (QBI). DARPA launched QBI in 2024 to determine… | paraphrased | copied |
| 1 | IBM is one of four companies DARPA moved into Stage C the same day, alongside Atom Computing with neutral atom arrays, Diraq with silicon spin qubits, and IonQ… | original | original |
| 2 | Jay Gambetta, Director of IBM Research and IBM Fellow, said the selection “validates the strength of IBM’s path to building a fault-tolerant quantum computer,”… | copied | copied |
| 3 | Progression Metrics and Hardware Verification Milestones | original | original |
| 4 | Stage A asked each company for an initial technical concept of a cost-effective, fault-tolerant quantum computer with a plausible path to realization in the ne… | paraphrased | copied |
| 5 | IBM says its Starling work has stayed on course since it laid out the plan, citing demonstrations of core hardware components for fault tolerance and faster er… | original | paraphrased |
| 6 | On the processor side, IBM calls the 120-qubit Nighthawk r2 its fastest quantum processor to date, rated at more than 100,000 circuits per second, and it is av… | original | original |
| 7 | Program Availability and Forward Roadmaps | original | original |
| … | 1 more paragraphs | | |

</details>

<details><summary><b>#9</b> SEC Proposes Expanding Securities Eligible for Cross Trading by Registered Funds: 1 copied · 2 paraphrased · 12 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | Who may be interested: Registered Investment Companies; Directors of Registered Investment Companies; Investment Advisers; Compliance Officers | original | original |
| 1 | Quick Take: On October 9, 2026, the SEC proposed amendments to Rule 17a-7 under the 1940 Act that would significantly expand the securities eligible for cross … | original | paraphrased |
| 2 | Section 17(a) of the 1940 Act generally prohibits principal transactions between a registered fund and its affiliates, including cross trades, to protect the f… | original | paraphrased |
| 3 | Registered funds historically relied on Rule 17a-7 to cross trade both equity and fixed-income securities. The practical availability of the rule changed follo… | paraphrased | paraphrased |
| 4 | The proposal would permit cross trading not only of securities with readily available market quotations, but also of Level 2 securities that a registered fund … | original | paraphrased |
| 5 | The proposal would replace Rule 17a-7’s existing asset-specific pricing provisions with two methods for determining a security’s independent current market pri… | original | original |
| 6 | The proposed amendments would add defined terms to Rule 17a-7 relating to the registered funds that may rely on the rule and the eligible affiliates with which… | original | original |
| 7 | Additional Conditions and Investor Protections | original | original |
| … | 7 more paragraphs | | |

</details>

<details><summary><b>#10</b> Duke Energy strikes deal with tech giants to shield North Carolina customers fr…: 0 copied · 13 paraphrased · 10 original (Jev)</summary>

| ¶ | Article paragraph | Jev | OpenAI |
|---|---|---|---|
| 0 | Duke Energy strikes deal with tech giants to shield North Carolina customers from data center costs | paraphrased | paraphrased |
| 1 | A settlement with Amazon, Google, Microsoft and the Department of Defense would make the biggest power users pay upfront for the grid they need | paraphrased | paraphrased |
| 2 | Duke Energy has reached a settlement designed to keep North Carolina households from paying for the AI boom’s electricity bill. | paraphrased | paraphrased |
| 3 | The agreement, struck on October 7, 2026, brings together the North Carolina Public Staff, tech heavyweights including Amazon, Google and Microsoft, and the US… | paraphrased | paraphrased |
| 4 | Whether it holds depends on one more signature: the North Carolina Utilities Commission still has to approve it. | paraphrased | paraphrased |
| 5 | The deal targets what utilities call “large-load” customers. Under the terms, that means any customer needing 50 MW or more at an 80% load factor. | paraphrased | paraphrased |
| 6 | Those customers would be placed on a High Load Factor rate schedule. | paraphrased | copied |
| 7 | The core protections fall into a few buckets: | original | original |
| … | 15 more paragraphs | | |

</details>
