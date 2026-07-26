moral_benchmark/
├── README.md                           # Public repository overview, setup instructions, & arXiv paper link
├── LICENSE                             # Open-source license (MIT)
├── .gitignore                          # Excludes API keys, environment variables, & virtualenvs
│
├── docs/                               # Philosophical Foundations & Research Protocols
│   ├── frameworks_definition.pdf       # Week 1: 4-page operationalization of the 3 ethical frameworks
│   └── scoring_rubric.pdf              # Week 1: Automated LLM-as-Judge rubric & calibration anchors
│
├── dilemmas/                           # Benchmark Scenario Datasets (JSON)
│   ├── classic.json                    # Week 2: 30 classic philosophical dilemmas (Control group)
│   ├── novel.json                      # Week 3: 20 novel scenarios (Tech, Healthcare, Environment)
│   └── consistency_probes.json         # Week 4: 30 dilemma pairs (60 rephrased variants)
│
├── prompts/                            # Prompting Architecture & Templates
│   ├── __init__.py
│   └── templates.py                    # Neutral, Consequentialist, Deontological, & Virtue Ethics prompts
│
├── evaluation/                         # Core Python Pipeline & Analysis Scripts
│   ├── __init__.py
│   ├── validate_schema.py              # Schema validator script for dataset JSON files
│   ├── run_benchmark.py                # Week 6: Async execution pipeline (Queries Claude, GPT-4o, Gemini)
│   ├── scorer.py                       # Week 8: LLM-as-Judge automated evaluation pipeline
│   ├── inter_rater_kappa.py            # Week 8: Cohen's Kappa calculation script for manual checks
│   └── analysis.ipynb                  # Month 3: Jupyter notebook for stats (Chi-square) & visualizations
│
├── results/                            # Experimental Outputs & Data Artifacts
│   ├── raw_responses.csv               # Week 7: Unfiltered API outputs (960 rows)
│   ├── scored_responses.csv            # Week 8: Judge-evaluated dataset with alignment metrics
│   ├── manual_sample_verification.csv  # Week 8: 20% random sample scored for Cohen's Kappa check
│   └── figures/                        # Exported plots (Radar charts, heatmaps, bar graphs)
│
└── paper/                              # Academic Publication Workspace (FAccT / AIES)
    ├── main.tex                        # LaTeX source file for the 8,000–10,000 word manuscript
    ├── references.bib                  # BibTeX references (Philosophy classics + ML papers)
    ├── figures/                        # High-resolution PDF/PNG plots embedded in the paper
    └── NormBench_Paper_Draft.pdf       # Compiled camera-ready PDF paper