import pandas as pd

def build_race_dataset(race_data):
    df_drivers = race_data["df_drivers"].copy()
    df_laps = race_data["df_laps"].copy()
    df_stints = race_data["df_stints"].copy()
    df_weather = race_data["df_weather"].copy()

    # Fazendo o merge do DataFrame das voltas com o dos pilotos:
    df = df_laps.merge(df_drivers, on=['driver_number'], how='left')

    # Fazendo o merge com o DataFrame dos stints:
    df = df.merge(df_stints, on=['driver_number'], how='left')

    # Mantém apenas os números de voltas que estão entre o início e o fim do stint:
    df = df[
        (df['lap_number'] >= df['lap_start']) &
        (df['lap_number'] <= df['lap_end'])
    ].copy()

    # Verifica se as voltas foram associadas a um stint:
    if df.empty:
        raise ValueError('Nenhuma volta foi associada a um stint!')

    stint_count = df.groupby(['driver_number', 'lap_number']).size()

    # Verifica se há voltas associadas a mais de um stint:
    if (stint_count > 1).any():
        raise ValueError("Há voltas associadas a mais de um stint!")

    # Adicionando uma nova coluna com a idade dos pneus:
    df['tyre_age'] = df['tyre_age_at_start'] + df['lap_number'] - df['lap_start']

    # Convertendo as colunas das datas para datetime UTC:
    df_weather['date'] = pd.to_datetime(df_weather['date'], utc=True)
    df['date_start'] = pd.to_datetime(df['date_start'], utc=True)

    # Criando as colunas que irão representar as condições climáticas:
    df['rainfall'] = pd.NA
    df['track_temperature'] = pd.NA
 
    for i, lap in df.iterrows():
        # Seleciona as condições climáticas que ocorreram durante a volta:
        lap_weather = df_weather[
            (df_weather['date'] >= lap['date_start']) &
            (df_weather['date'] <= lap['date_start'] + pd.Timedelta(lap['lap_duration'], unit='s'))
        ]   

        # Verifica se o DataFrame não está vazio:
        if not lap_weather.empty:
            df.loc[i, 'rainfall'] = lap_weather['rainfall'].max()
            df.loc[i, 'track_temperature'] = lap_weather['track_temperature'].mean()

    # Retorna o DataFrame apenas com as colunas que serão utilizadas
    return df[['driver_number', 'full_name', 'lap_number', 'date_start', 'lap_duration', 
            'lap_start', 'lap_end', 'compound', 'tyre_age_at_start', 'tyre_age', 
            'rainfall', 'track_temperature']]

def build_lap_reference(race_dataset):
    df = race_dataset.copy()

    df = df.dropna(subset=['compound', 'tyre_age', 'lap_duration'])

    df = df[df['lap_duration'] > 0] # filtra apenas as voltas com duração maior do que 0

    # Cria uma referência das voltas, calculando a mediana da duração da e a
    # quantidade de valores de cada volta para cada combinação de composto de 
    # pneus e idade dos pneus:
    lap_reference = race_dataset.groupby(['compound', 'tyre_age']).agg(
        median_lap_time=('lap_duration', 'median'),
        size=('lap_duration', 'count')
    ).reset_index()

    return lap_reference