"""Fake Job Posting Detection: data and ML pipeline.

Stages (one module each):
    gather.py   -> 1. data gathering and validation   (Step 2.1)
    clean.py    -> 2. data cleaning                     (Step 2.3)
    split.py    -> duplicate/company-aware splitting    (Step 2.4)
    features.py -> 3. feature engineering               (Step 2.5)
    model.py    -> 4. model                             (Phase 3)
    evaluate.py -> 5. accuracy and performance metrics  (Phase 3)
"""
