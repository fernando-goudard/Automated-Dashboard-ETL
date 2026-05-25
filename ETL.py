import argparse
from pathlib import Path
import sys
from datetime import datetime, timedelta
import pandas as pd
from sqlite3 import connect
from itertools import product
from datetime import time


# Como estamos trabalhando com um dataset estatico vou fixar as datas limite disponíveis para garantir
# que nosso programa não tentará puxar registros fora desse periodo.
dataset_max_date = '2025-03-11'
dataset_min_date = '2025-01-01'

# Novamente por ser um projeto com um dataset estático vou utilizar os valores para horario de ponta
# 'hardcoded' para reduzir um pouco a complexidade, mas esses valores poderiam ser inclusos junto das
# tarifas ou em uma tabela dedicada no banco
start_ponta = time(17,30)
end_ponta = time(20,30+1)

def get_log(path, start_date, end_date):
    with connect(path) as conn:
        query = f'''
                    SELECT *
                    FROM log
                    WHERE DATE(timestamp) BETWEEN '{start_date}' AND '{end_date}';
                    '''
        df = pd.read_sql_query(query, conn, parse_dates={'timestamp': '%Y-%m-%d %H:%M:%S'})
    return df

def get_tarifa(path):
    with connect(path) as conn:
        query = f'''
                    SELECT *
                    FROM tarifa;
                    '''
        df = pd.read_sql_query(query, conn)
    return df

def parse_input():
    # vamos criar uma interface simples com duas ou tres aplicações para definir o periodo que será
    # utilizado no ETL
    parser = argparse.ArgumentParser(
        prog='Smart_manufacturing_ETL',
        description='Transforms raw log data from smart machines to populate a predictive maintenance dashboard'
    )
    parser.add_argument('path', type=Path, help='path to raw log')
    parser.add_argument('mode', type=int, choices=[1,2,3], help='operation mode, 1=gets start and end date, 2=gets number of days and assume end date as current date, 3=gets all data')
    parser.add_argument('--start_date', required=False, help='start date, required for mode 1')
    parser.add_argument('--end_date', required=False, help='end date, required for mode 1')
    parser.add_argument('--n_days', required=False, type=int, help='number of days, required for mode 2')
    args = parser.parse_args()

    # vamos confirmar que recebemos os valores que precisamos para cada modo de operação e aproveitar
    # para definir os valores de data inicial e final para o programa pricipal
    if not args.path.is_file():
        raise ValueError('Database not found')
    
    if args.mode == 1:
        if args.start_date is None or args.start_date is None:
            raise ValueError('Start or End date missing')
    elif args.mode == 2: 
        if args.n_days is None:
            raise ValueError('Number of days missing')
        # como estamos trabalhando com um dataset fixo vou limitar a data maxima desse modo à 
        # ultima data disponível no dataset
        args.end_date = dataset_max_date
        args.start_date = (datetime.strptime(args.end_date, '%Y-%m-%d') - timedelta(days=args.n_days)).date()
    elif args.mode == 3:
        with connect(args.path) as conn:
            args.end_date =  conn.execute('SELECT DATE(MAX(timestamp)) FROM log;').fetchone()[0]
            args.start_date = conn.execute('SELECT DATE(MIN(timestamp)) FROM log;').fetchone()[0]

    return args

def calc_energy_data(df, ponta_strt, ponta_end):
    df['ts_15'] = df['timestamp'].dt.round('15min')

    machines = df['machine_id'].unique()
    times = df['ts_15'].unique()

    base_df = pd.DataFrame(product(times, machines)).sort_values([0,1], ascending=True)
    base_df.columns = ['ts_15','machine_id']

    cols = ['ts_15','machine_id']
    df_g = df.groupby(cols, observed=False, as_index=False).agg({'energy_consumption':'mean'})

    df_g = pd.merge(base_df, df_g, on=cols, how='left')

    for machine in df_g['machine_id'].unique():
        mask = (df_g['machine_id'] == machine)
        df_g.loc[mask,'energy_consumption'] = df_g.loc[mask,'energy_consumption'].interpolate(
            method='linear', axis=0, limit_direction='both')
        
    df_energy = df_g.groupby('ts_15', as_index=False).agg({'energy_consumption':'sum'})
    df_energy.columns = ['ts_15','demanda']
    df_energy['consumo'] = df_energy['demanda']/4

    df_energy['ponta'] = False
    ponta = df_energy['ts_15'].dt.time.between(ponta_strt, ponta_end)
    df_energy.loc[ponta,'ponta'] = True
    df_energy['date'] = df_energy['ts_15'].dt.date

    return df_energy

def calc_costs(df, tarifas):
    df_cons = df[['date','ts_15','ponta']].copy()
    df_dem = df.groupby(['date','ponta'], as_index=False).agg({'demanda':'max'})
    df_dem.columns = ['date','ponta','medicao']

    for tarifa in tarifas['tarifa'].unique():
        mask = tarifas['tarifa'] == tarifa

        te, tusd_consumo = tarifas.loc[mask,'te'].item(), tarifas.loc[mask,'tusd_consumo'].item()
        df_cons.loc[~df['ponta'],tarifa] = ((df[~df['ponta']]['consumo']*te) + (df[~df['ponta']]['consumo']*tusd_consumo))/1000
        
        te_ponta, tusd_consumo_ponta = tarifas.loc[mask,'te_ponta'].item(), tarifas.loc[mask,'tusd_consumo_ponta'].item()
        df_cons.loc[df['ponta'],tarifa] = ((df[df['ponta']]['consumo']*te_ponta) + (df[df['ponta']]['consumo']*tusd_consumo_ponta))/1000
        
        tusd_demanda, tusd_demanda_ponta = tarifas.loc[mask,'tusd_demanda'].item(), tarifas.loc[mask,'tusd_demanda_ponta'].item()

        df_dem.loc[~df_dem['ponta'], tarifa] = df_dem.loc[~df_dem['ponta'], 'medicao']*tusd_demanda
        df_dem.loc[df_dem['ponta'], tarifa] = df_dem.loc[df_dem['ponta'], 'medicao']*tusd_demanda_ponta
    
    df_dem = df_dem.melt(id_vars=['date','ponta','medicao'],
                             var_name='tarifa',
                             value_name='demanda')
    df_dem = df_dem.sort_values(['date','ponta'], ascending=True).reset_index(drop=True)

    df_cons = df_cons.melt(id_vars=['date', 'ts_15','ponta'],
                             var_name='tarifa',
                             value_name='consumo')
    df_cons = df_cons.sort_values(['ts_15'], ascending=True).reset_index(drop=True)

    return df_cons, df_dem

def calc_failure_data(df):
    df_log = df[['timestamp','machine_id','failure_type']].copy()

    df_fails = pd.get_dummies(df_log, columns=['failure_type'], prefix='', prefix_sep='', dtype='int64')
    df_fails.columns = df_fails.columns.str.lower()
    df_fails.columns = df_fails.columns.str.replace(' ','_')

    df_fails['date'] = df_fails['timestamp'].dt.date
    df_fails_d = df_fails.groupby(['date','machine_id'], as_index=False).agg({
        'electrical_fault':'sum',
        'overheating':'sum',
        'pressure_drop':'sum',
        'vibration_issue':'sum'
    })

    df_fails_l = df_fails_d.melt(id_vars=['date','machine_id'],
                             var_name='falha',
                             value_name='quantidade')
    return df_fails_l.sort_values(['date','machine_id'], ascending=True).reset_index(drop=True)

def output_tables(df_failures, df_consumo, df_demanda):
    df_failures.to_csv('falhas.csv', index=False)
    df_consumo.to_csv('consumo.csv', index=False)
    df_demanda.to_csv('demanda.csv', index=False)

if __name__ == "__main__":
    
    try:
        args = parse_input()
    except ValueError as e:
        sys.exit(f'Argument error caught: {e}')
    print('Input interpretada com sucesso')

    df_log = get_log(args.path, args.start_date, args.end_date)
    print('Tabela Logs acessada com sucesso')

    df_tarifa = get_tarifa(args.path)
    print('Tabela Tarifa acessada com sucesso')

    df_energy = calc_energy_data(df_log, start_ponta, end_ponta)
    print('Tabela de consumo de energia calculada com sucesso')

    df_failures = calc_failure_data(df_log)
    print('Tabela de falhas calculada com sucesso')
    
    df_consumo, df_demanda = calc_costs(df_energy, df_tarifa)
    print('Custos de consumo de energia calculados com sucesso')

    output_tables(df_failures, df_consumo, df_demanda)
    print('Tabelas exportadas com sucesso')
    
    sys.exit(0)