import pandas as pd

def build_race_dataset(race_data):
    df_drivers = race_data["df_drivers"].copy()
    df_laps = race_data["df_laps"].copy()
    df_stints = race_data["df_stints"].copy()
    df_weather = race_data["df_weather"].copy()
    df_pit = race_data["df_pit"].copy()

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
    df_weather['date'] = pd.to_datetime(df_weather['date'], utc=True, format='ISO8601')
    df['date_start'] = pd.to_datetime(df['date_start'], utc=True, format='ISO8601')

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

    # Identifica as voltas dos pit stops:
    pit_laps = df_pit[['lap_number', 'driver_number']].drop_duplicates()

    # Remove as voltas de entrada e saída no pit stop:
    df = df.merge(pit_laps.assign(is_pit_in_lap=True),
                  on=['driver_number', 'lap_number'],
                  how='left'
                  )
    df['is_pit_in_lap'] = df['is_pit_in_lap'].astype('boolean').fillna(False)
    df['is_pit_out_lap'] = df['is_pit_out_lap'].astype('boolean').fillna(False)

    df = df[~df['is_pit_in_lap'] & 
            ~df['is_pit_out_lap']
            ].copy()

    # Retorna o DataFrame apenas com as colunas que serão utilizadas
    return df[['driver_number', 'full_name', 'date_start', 'is_pit_out_lap',
               'lap_duration', 'lap_number', 'lap_start', 'lap_end',
               'compound', 'tyre_age_at_start', 'tyre_age', 'rainfall', 
               'track_temperature']]

def build_lap_reference_dataset(race_dataset):
    df = race_dataset.copy()

    df = df.dropna(subset=['compound', 'tyre_age', 'lap_duration', 'rainfall'])

    df = df[df['lap_duration'] > 0] # filtra apenas as voltas com duração maior do que 0

    # Cria uma referência das voltas, calculando a mediana da duração da e a
    # quantidade de valores de cada volta para cada combinação de composto de 
    # pneus, idade dos pneus e condição de chuva:
    lap_reference = df.groupby(['compound', 'tyre_age', 'rainfall']).agg(
        median_lap_time=('lap_duration', 'median'),
        size=('lap_duration', 'count')
    ).reset_index()

    # Filtra uma quantidade mínima de valores:
    lap_reference = lap_reference[lap_reference['size'] >= 3]

    return lap_reference

def build_pit_reference_dataset(df_pit):
    #  Verifica se o DataFrame está vazio:
    if df_pit.empty:
        return pd.DataFrame()

    # Cria uma referência dos pit stops, calculando a mediana da duração no
    # pit lane, no pit stop e a quantidade de valores dos pit stops:
    return pd.DataFrame([{
        "median_lane_duration": df_pit['lane_duration'].median(),
        "median_stop_duration": df_pit['stop_duration'].median(),
        "pit_stop_count": df_pit['lap_number'].count()
    }])

def filter_nonstandard_laps(race_dataset, df_race_control):
    df = race_dataset.copy()
    race_control = df_race_control.copy()

    #  Verifica se o DataFrame está vazio:
    if race_control.empty:
        return df

    # Bandeira Amarela:
    yellow_flag = race_control[(race_control['category'] == 'Flag') & 
                                  (race_control['flag'].isin(['YELLOW', 'DOUBLE YELLOW']))
                                  ]

    # Safety Car:
    safety_car = race_control[race_control['category'] == 'SafetyCar']

    # Concatena Bandeira Amarela e Safety Car:
    nonstandard_laps = pd.concat([yellow_flag, safety_car], ignore_index=True)

    # Filtra apenas eventos considerados a uma volta e remove duplicatas:
    nonstandard_laps = nonstandard_laps[
        nonstandard_laps['lap_number'].notna()
        ][['driver_number', 'lap_number', 'scope']].drop_duplicates()

    # Eventos com scope Track e Sector relacionam-se com todos os pilotos:
    global_laps = nonstandard_laps[
        nonstandard_laps['scope'].isin(['Track', 'Sector'])
        ]['lap_number'].unique()

    # Eventos com scope Driver relacionam-sem com apenas um piloto:
    driver_laps = nonstandard_laps[
        nonstandard_laps['scope'] == 'Driver'
        ][['driver_number', 'lap_number']].drop_duplicates()

    # Remove as voltas relacionadas a eventos com scope Track:
    df = df[~df['lap_number'].isin(global_laps)]

    # Remove as voltas relacionadas a eventos com scope Driver:
    df = df.merge(driver_laps.assign(affected=True), 
                  on=['driver_number', 'lap_number'], 
                  how='left'
                  )
    df = df[df['affected'].isna()].drop(columns='affected')

    return df
