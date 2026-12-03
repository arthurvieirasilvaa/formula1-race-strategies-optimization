from data import get_race_session_key, get_race_data, save_files
from preprocessing import build_race_dataset, build_lap_reference_dataset, build_pit_reference_dataset, filter_nonstandard_laps

import pandas as pd

def run():
    session_key = get_race_session_key(2026, "Bahrain", "Kuala Lumpur")
    
    race_data = get_race_data(session_key)
    race_dataset = build_race_dataset(race_data)
    lap_reference_dataset = build_lap_reference_dataset(race_dataset)    
    race_dataset = filter_nonstandard_laps(race_dataset, race_data["df_race_control"])
    pit_reference_dataset = build_pit_reference_dataset(race_data["df_pit"])

    save_files(race_data, race_dataset, lap_reference_dataset, pit_reference_dataset)

if __name__ == '__main__':
    run()