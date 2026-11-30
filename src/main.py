from data import get_race_session_key, get_race_data, save_files
from preprocessing import build_race_dataset, build_lap_reference

def run():
    session_key = get_race_session_key(2023, "Bahrain")
    
    race_data = get_race_data(session_key)
    race_dataset = build_race_dataset(race_data)
    lap_reference = build_lap_reference(race_dataset)

    save_files(race_data, race_dataset, lap_reference)

if __name__ == '__main__':
    run()