# Notebook starter (run in Jupyter/VSCode)
import pandas as pd
import numpy as np

from src.config import BIZINT_FILE, GLOBAL_MULTI_FILE, GLOBAL_SINGLE_FILE, ADIS_FILE
from src.io_utils import load_bizint, load_global_multi, load_global_single, load_adis
from src.profiling_utils import inspect_summary, data_dictionary, add_engineered_features, correlation_matrix
from src.plots import plot_missingness

biz = load_bizint(BIZINT_FILE)
gd_multi = load_global_multi(GLOBAL_MULTI_FILE)
gd_single = load_global_single(GLOBAL_SINGLE_FILE)
adis = load_adis(ADIS_FILE)

print('BizInt summary:', inspect_summary(biz))
plot_missingness(biz, 'BizInt')

dd_biz = data_dictionary(biz, 'BizInt')
dd_biz.head()
