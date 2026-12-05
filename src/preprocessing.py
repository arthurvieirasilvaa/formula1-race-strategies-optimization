import pandas as pd

def build_race_dataset(race_data):
    df_drivers = race_data["df_drivers"].copy()
    df_laps = race_data["df_laps"].copy()
    df_stints = race_data["df_stints"].copy()
    df_weather = race_data["df_weather"].copy()
    df_pit = race_data["df_pit"].copy()

    # Filtra apenas as voltas com durações válidas:
    df_laps = df_laps[(df_laps['lap_duration'].notna()) & (df_laps['lap_duration'] > 0)].copy()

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

    original_laps = df_laps[['driver_number', 'lap_number']].drop_duplicates()
    associated_laps = df[['driver_number', 'lap_number']].drop_duplicates()

    check_laps = original_laps.merge(
        associated_laps,
        on=['driver_number', 'lap_number'],
        how='left',
        indicator=True
    )

    unmatched_laps = check_laps[check_laps['_merge'] == 'left_only']

    # Verifica se todas as as voltas originais encontraram um stint:
    if not unmatched_laps.empty:
        raise ValueError(f'{len(unmatched_laps)} voltas não foram associadas a nenhum stint!')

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
    pit_laps = df_pit[['lap_number', 'driver_number']].dropna().drop_duplicates()

    df = df.merge(pit_laps.assign(is_pit_in_lap=True),
                  on=['driver_number', 'lap_number'],
                  how='left'
                  )
    df['is_pit_in_lap'] = df['is_pit_in_lap'].astype('boolean').fillna(False)
    df['is_pit_out_lap'] = df['is_pit_out_lap'].astype('boolean').fillna(False)

    # Retorna o DataFrame apenas com as colunas que serão utilizadas
    return df[['driver_number', 'full_name', 'date_start', 'lap_duration',
               'lap_number', 'lap_start', 'lap_end', 'is_pit_in_lap',
               'is_pit_out_lap', 'compound', 'tyre_age_at_start', 'tyre_age', 
               'rainfall']]

def build_lap_reference_dataset(race_dataset):
    df = race_dataset.copy()

    # Remove voltas relacionadas aos pit stops:
    df = df[~df['is_pit_in_lap'] & ~df['is_pit_out_lap']]

    df = df.dropna(subset=['compound', 'tyre_age', 'lap_duration'])

    # Cria uma referência das voltas, calculando a mediana da duração da e a
    # quantidade de valores de cada volta para cada combinação de composto de 
    # pneus, idade dos pneus e condição de chuva:
    lap_reference = df.groupby(['compound', 'tyre_age', 'rainfall']).agg(
        median_lap_time=('lap_duration', 'median'),
        size=('lap_duration', 'count')
    ).reset_index()

    # Adiciona uma coluna para verificar se o size é o valor mínimo adequado:
    lap_reference['reliable'] = lap_reference['size'] >= 3

    return lap_reference

def filter_nonstandard_laps(race_dataset, df_race_control):
    df = race_dataset.copy()
    race_control = df_race_control.copy()

    # Verifica se o DataFrame está vazio:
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

def estimate_normal_lap_time(lap, lap_reference_dataset):
    # Seleciona as voltas com os mesmos compostos de pneus:
    laps = lap_reference_dataset[lap_reference_dataset['compound'] == lap['compound']].copy()

    # Mantém a mesma condição de chuva:
    if pd.isna(lap['rainfall']):
        laps = laps[laps['rainfall'].isna()]

    else:
        laps = laps[laps['rainfall'] == lap['rainfall']]

    # Verifica se as voltas estão vazias:
    if laps.empty:
        return None

    # Filtra o size com o valor mínimo adequado:
    reliable_laps = laps[laps['reliable']]

    # Verifica se as voltas com valor mínimo adequado do size não estão vazias:
    if not reliable_laps.empty:
        laps = reliable_laps

    # Seleciona a idade do pneu mais adequada:
    laps['tyre_age_difference'] = (laps['tyre_age'] - lap['tyre_age']).abs()
    min_tyre_age_difference = laps['tyre_age_difference'].min()
    laps = laps[laps['tyre_age_difference'] == min_tyre_age_difference]

    # Se houver mais de uma volta, utiliza uma média ponderada usando size:
    return (laps['median_lap_time'] * laps['size']).sum() / laps['size'].sum()

def estimate_pit_losses(race_dataset, lap_reference_dataset, df_pit):
    pit_losses = []

    for _, pit in df_pit.iterrows():
        # Obtém o número do piloto e o número da volta:
        driver = pit['driver_number']
        lap = pit['lap_number']

        # Obtém a volta de entrada no pit stop:
        pit_in_lap = race_dataset[(race_dataset['driver_number'] == driver) &
                                  (race_dataset['lap_number'] == lap) &
                                  (race_dataset['is_pit_in_lap'])]

        # Obtém a volta de saída do pit stop:
        pit_out_lap = race_dataset[(race_dataset['driver_number'] == driver) &
                                    (race_dataset['lap_number'] == lap+1) &
                                    (race_dataset['is_pit_out_lap'])]

        # Ignora se as voltas estão vazias:
        if pit_in_lap.empty or pit_out_lap.empty:
            continue

        # Transforma as linhas do DataFrame em uma Series:
        pit_in_lap = pit_in_lap.iloc[0]
        pit_out_lap = pit_out_lap.iloc[0]

        # Estima o tempo normal das voltas:
        expected_in_lap = estimate_normal_lap_time(pit_in_lap, lap_reference_dataset)
        expected_out_lap = estimate_normal_lap_time(pit_out_lap, lap_reference_dataset)

        # Ignora se os valores são None:
        if expected_in_lap is None or expected_out_lap is None:
            continue

        pit_in_loss = pit_in_lap['lap_duration'] - expected_in_lap
        pit_out_loss = pit_out_lap['lap_duration'] - expected_out_lap
        pit_loss = pit_in_loss + pit_out_loss

        pit_losses.append({
            "driver_number": driver,
            "lap_number": lap,
            "pit_in_loss": pit_in_loss,
            "pit_out_loss": pit_out_loss,
            "pit_loss": pit_loss
        })

    df_pit_losses = pd.DataFrame(pit_losses)

    # Verifica se o DataFrame está vazio:
    if df_pit_losses.empty:
        return df_pit_losses, None

    return df_pit_losses, {"mean_pit_loss": df_pit_losses['pit_loss'].mean(), 
                           "median_pit_loss": df_pit_losses['pit_loss'].median(), 
                           "pit_stop_count": len(df_pit_losses)}
