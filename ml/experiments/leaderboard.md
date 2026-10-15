# PBL-2 Model Optimization Leaderboard

> Evaluated on Validation Set (`val.csv`). Test set strictly held out until final selection.

| Rank | Experiment ID | Architecture | Imbalance Strategy | Augmentation | Val Bal Acc | Val Macro F1 | Val Acc | Score | Duration (s) |
|:---:|:---|:---|:---|:---|:---:|:---:|:---:|:---:|:---:|
| 1 | **EXP-05_resnet18** | resnet18 | weighted_loss_only | baseline | 0.7576 | 0.7361 | 0.7486 | 0.7447 | 1800.9 |
| 2 | **EXP-01_weighted_loss_only** | mobilenet_v3_small | weighted_loss_only | baseline | 0.6947 | 0.6430 | 0.6893 | 0.6637 | 720.5 |
| 3 | **EXP-02_weighted_sampler_only** | mobilenet_v3_small | weighted_sampler_only | baseline | 0.6530 | 0.6323 | 0.6893 | 0.6406 | 826.3 |
| 4 | **EXP-03_clinical_aug** | mobilenet_v3_small | weighted_loss_only | clinical_conservative | 0.6745 | 0.6126 | 0.6582 | 0.6374 | 733.4 |
| 5 | **EXP-04_focal_loss** | mobilenet_v3_small | focal_loss | baseline | 0.6489 | 0.6137 | 0.6299 | 0.6278 | 790.3 |
| 6 | **EXP-00_baseline** | mobilenet_v3_small | both (sampler+loss) | baseline | 0.6649 | 0.5361 | 0.4944 | 0.5876 | 490.0 |