import requests
import pandas as pd

from pathlib import Path

DATA_DIR = Path('data')
BASE_URL = 'https://api.openf1.org/v1'

def get_data(endpoint, params=None):
    r = requests.get(f'{BASE_URL}/{endpoint}', params=params, timeout=30)

    r.raise_for_status()

    data = r.json()

    return pd.DataFrame(data)

def get_race_session_key(year, country, location):
    # Obtém os dados de um Grande Prêmio:
    df_meeting = get_data('meetings', {"year": year, "country_name": country, "location": location})

    # Verifica se o DataFrame está vazio:
    if df_meeting.empty:
        raise ValueError("O Grande Prêmio não foi encontrado!")

    # Seleciona o Grande Prêmio:
    df_meeting = df_meeting[df_meeting['meeting_name'].str.contains('Grand Prix', case=False, na=False)]
    
    # Verifica se o DataFrame está vazio:
    if df_meeting.empty:
        raise ValueError("O Grande Prêmio não foi encontrado!")

    # Seleciona apenas o Grande Prêmio que não foi cancelado: 
    df_meeting = df_meeting[df_meeting['is_cancelled'].eq(False)]

    # Verifica se o DataFrame está vazio:
    if df_meeting.empty:
        raise ValueError("O Grande Prêmio não foi encontrado!")

    # Verifica se o DataFrame possui mais de um Grande Prêmio:
    if len(df_meeting) > 1:
        raise ValueError('Mais de um Grande Prêmio foi encontrado!')
    
    meeting_key = df_meeting.iloc[0]['meeting_key']

    # Obtém as sessões do Grande Prêmio:
    df_session = get_data('sessions', {"meeting_key": meeting_key})

    # Seleciona apenas a corrida:
    df_race_session = df_session[df_session['session_name'] == 'Race']

    # Verifica se o DataFrame está vazio:
    if df_race_session.empty:
        raise ValueError("Sessão de corrida não encontrada!")

    return int(df_race_session.iloc[0]['session_key'])

def get_race_data(session_key):
    # Obtém os pilotos da corrida:
    df_drivers = get_data('drivers', {"session_key": session_key})

    # Obtém as voltas da corrida:
    df_laps = get_data('laps', {"session_key": session_key})

    # Obtém os stints da corrida:
    df_stints = get_data('stints', {"session_key": session_key})

    # Obtém as condições climáticas da corrida:
    df_weather = get_data('weather', {"session_key": session_key})

    # Obtém os pit stops da da corrida:
    df_pit = get_data('pit', {"session_key": session_key})

    # Obtém os controle da corrida:
    df_race_control = get_data('race_control', {"session_key": session_key})

    return {
        "df_drivers": df_drivers,
        "df_laps": df_laps,
        "df_stints": df_stints,
        "df_weather": df_weather,
        "df_pit": df_pit,
        "df_race_control": df_race_control
    }

def save_files(race_data, race_dataset, lap_reference_dataset, pit_reference_dataset):
    DATA_DIR.mkdir(exist_ok=True)

    filenames = {
        "df_drivers": "pilotos_corrida.csv",
        "df_laps": "voltas_corrida.csv",
        "df_stints": "stints_corrida.csv",
        "df_weather": "clima_corrida.csv",
        "df_pit": "pit_stops_corrida.csv",
        "df_race_control": "controle_corrida.csv"
    }

    for key, filename in filenames.items():
        race_data[key].to_csv(DATA_DIR / filename, sep=';', index=False)

    race_dataset.to_csv(DATA_DIR / 'dados_corrida.csv', sep=';', index=False)
    lap_reference_dataset.to_csv(DATA_DIR / 'referencia_voltas_corrida.csv', sep=';', index=False)
    pit_reference_dataset.to_csv(DATA_DIR / 'referencia_pit_stops_corrida.csv', sep=';', index=False)
