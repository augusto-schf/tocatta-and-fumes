import pandas as pd
import numpy as np
from src.config import DATA_PATH

data = pd.read_csv(DATA_PATH)

def log_scale(x : float) -> float:
    return np.log(1 + x)
def min_max(x : np.ndarray) -> float:
    return (x - np.min(x)) / (np.max(x) - np.min(x))

# filter invalid values from data and take log_scale
data                = data.replace(-999.0, np.nan)
data["DataHora"]    = pd.to_datetime(data["DataHora"])
data["FRP"]         = min_max(log_scale(data["FRP"]))
data["DiaSemChuva"] = min_max(log_scale(data["DiaSemChuva"]))

# agroup dayswithoutrain preciptation firerisk by day
# and take the mean in 7 days groups
cols = ["DiaSemChuva", "Precipitacao", "RiscoFogo", "FRP"] # necessary columns
diary_data = data.set_index("DataHora")[cols].resample("D").mean() # mean by day
diary_data["Volume"] = data.set_index("DataHora").resample("D").size() # number of fires
diary_data["Volume"] = min_max(log_scale(diary_data["Volume"]))
diary_data = diary_data.interpolate(method="linear", limit_area="inside").fillna(0) # interpolate nan data
diary_data_mean = diary_data.rolling(7, center=True, min_periods=1).mean() # mean of 7 days
qtd_days = len(diary_data_mean)