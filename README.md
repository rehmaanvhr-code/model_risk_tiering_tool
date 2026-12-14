# Model risk tiering tool

From 1 May 2027 every federally regulated financial institution in Canada must manage model risk under the revised OSFI Guideline E-23, which covers AI and machine learning models alongside traditional ones. The guideline asks for three things in sequence: an inventory of models, a risk rating for each, and controls whose intensity follows the rating. This repo does all three for a model inventory held as a csv file. It rates each model, assigns a review cycle and approval level, and flags gaps such as overdue reviews and missing inventory fields.

## Connection to the research

This is the applied side of "The Mathematical Architecture of Artificial Intelligence in Finance" (Rehman, 2026). That paper is about how the models work. This repo is about what a bank owes a supervisor once it uses them. The sample inventory includes the kinds of model the paper covers, among them a credit scorecard, a value at risk engine, an expected loss model and an LSTM equity ranking model like the one in the `lstm-stock-ranking` repo, next to newer entries such as a customer service chatbot and an autonomous alert triage agent.

## How the rating works

Section C.2 of the guideline names the factors a rating should consider. The tool scores each from 1 to 5.

1. Quantitative: portfolio materiality and potential financial impact
2. Qualitative: business criticality, complexity, autonomy, reliability of data inputs, customer impact and regulatory risk

The score is the average of the two group means. Below 2 is low, 2 to 3 medium, 3 to 4 high, and 4 or above critical. Two rules can raise a rating. A model that makes autonomous decisions with high customer impact is rated at least high, and so is a model with the maximum regulatory risk. The first rule exists because small agentic pilots would otherwise score low on materiality and escape review. In the sample it lifts the alert triage agent from medium to high.

## What the tiers trigger

| Tier | Review cycle | Monitoring | Approval | Independent review |
|---|---|---|---|---|
| Low | 36 months | yearly | model owner | self assessment |
| Medium | 24 months | twice a year | business unit head | targeted review |
| High | 12 months | quarterly | model risk committee | full validation |
| Critical | 12 months | monthly | senior management | full validation and challenger model |

## How to run

```
pip install -r requirements.txt
python tiering.py
python tiering.py path/to/inventory.csv
pytest
```

## Outputs

`outputs/tiered_inventory.csv` has the score, tier, assigned controls and gaps for every model. `outputs/tiering_report.md` is a readable version. `outputs/tier_summary.png` counts models and models with gaps by tier. The overdue review check uses the date the script is run, so the committed outputs reflect December 2026.

## Accuracy note

E-23 is principles based. It lists the factors a rating should weigh and what should vary with the rating, and it leaves the scheme to each institution. The weights, thresholds, override rules and the intensity table above are my own design, offered as one reasonable reading. The inventory fields follow the guideline's appendix on information tracking. The sample inventory is fictional.

## Limitations

Scores from 1 to 5 are judgement calls and two assessors will differ. The tool rates inherent risk only and does not adjust for the quality of controls already in place. Dependencies between models are recorded but not used, although the guideline expects institutions to consider downstream impact.

Saif Rehman, MMAI, Smith School of Business, Queen's University
