# 1. Three public datasets, downloaded at run time

Date: 2026-12-14. Status: accepted.

## Options compared
| Need | Picked | Rejected, and why |
|---|---|---|
| Orders, delivery, reviews with stars | Olist, from Olist's own GitHub repo (MIT), pinned commit | Kaggle copy: needs an account; Hugging Face review subset: undocumented labels |
| Customers who come back (churn) | UCI Online Retail II (CC BY 4.0), 2009-2011 | Olist: 3% of customers order twice, churn there is near meaningless |
| Real A/B experiments | ASOS Digital Experiments (OSF, CC BY 4.0), 78 experiments | Kaggle "ab_data": account, single synthetic test |
| Review text in another language | Olist reviews (Portuguese) | Amazon Reviews 2023: no license stated on the dataset card |

## Decision
- `shopml fetch` downloads 8 files from pinned URLs, checks SHA-256, retries with backoff, and is idempotent. Nothing is committed.
- Each table has a pandera contract. The contracts caught 2 real issues: an experiment arm numbered 0, and 787 ASOS checkpoints with zero users or a missing variance (dropped and logged).
- Olist's Kaggle release is CC BY-NC-SA 4.0 while the GitHub repo is MIT; the stricter terms are followed: no redistribution, showcase use.

## Sources
- https://github.com/olist/work-at-olist-data
- https://archive.ics.uci.edu/dataset/502/online+retail+ii
- https://osf.io/64jsb (Liu et al., "Datasets for Online Controlled Experiments", NeurIPS 2021)
