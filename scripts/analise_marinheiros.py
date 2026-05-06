import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from scipy import stats
import argparse
import os
import re
import sys


# ========== CONFIGURAÇÕES ==========
DEFAULT_ANOS = [2020, 2021, 2022, 2023, 2024, 2025]


def obter_config_da_linha_de_comando():
    parser = argparse.ArgumentParser(
        description='Analisa os dados EAMES por ano ou para um ano específico.',
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            'Uso:\n'
            '  python scripts/analise_marinheiros.py\n'
            '  python scripts/analise_marinheiros.py --ano 2022\n'
            '  python scripts/analise_marinheiros.py --anos 2021 2022 2023 --sem-graficos\n'
        )
    )
    parser.add_argument(
        '--ano',
        type=int,
        help='Ano único a ser carregado (ex.: --ano 2022).'
    )
    parser.add_argument(
        '--anos',
        type=int,
        nargs='+',
        help='Lista de anos a ser carregada (ex.: --anos 2021 2022 2023).'
    )
    parser.add_argument(
        '--sem-graficos',
        action='store_true',
        help='Executa a análise sem abrir ou salvar os gráficos.'
    )

    args = parser.parse_args()

    if args.ano is not None and args.anos is not None:
        parser.error('Use --ano ou --anos, mas não os dois ao mesmo tempo.')

    if args.ano is not None:
        args.anos = [args.ano]

    if not args.anos:
        args.anos = DEFAULT_ANOS

    return args


config = obter_config_da_linha_de_comando()
anos = config.anos
sem_graficos = config.sem_graficos
SCRIPT_DIR = os.path.dirname(os.path.realpath(__file__))
print(f"Diretório do script: {SCRIPT_DIR}")
caminho_base = os.path.join(SCRIPT_DIR, '..', 'dados_eames')

# Lista de avaliações e seus nomes nas colunas
avaliacoes = {
    'av1': 'av1',
    'av2': 'av2',
    'trabalho': 'trabalho',
    'av3': 'av3',
    'av4': 'av4'
}

def ler_arquivo_eames(caminho_arquivo):
    """
    Lê arquivo CSV no formato específico da EAMES:
    - Cabeçalhos de pelotão
    - Linha de colunas após cada cabeçalho
    - Dados dos alunos
    - Notas com vírgula decimal
    """
    
    # Mapeamento para normalizar variações de nomes de áreas
    mapeamento_areas = {
        'A': 'APOIO',
        'APOIO': 'APOIO',
        'E': 'ELETROELETRÔNICA',
        'ELET': 'ELETROELETRÔNICA',
        'ELETRO': 'ELETROELETRÔNICA',
        'M': 'ELETROMECÂNICA',
        'ELMEC': 'ELETROMECÂNICA',
        'MECAN': 'ELETROMECÂNICA'
    }
    
    def extrair_area_do_numero(numero):
        """Extrai a área a partir do prefixo do número do aluno (ex: A1-1006 → A → APOIO)"""
        if numero:
            # Padrão: letra seguida de dígito, hífen e mais dígitos (ex: A1-1006)
            match = re.match(r'^([A-Za-z])\d+-', numero)
            if match:
                prefixo = match.group(1).upper()
                return mapeamento_areas.get(prefixo, None)
        return None
    
    dados = []
    pelotao_atual = None
    instrutor_atual = None
    
    with open(caminho_arquivo, 'r', encoding='utf-8') as f:
        linhas = f.readlines()
    
    # Aceita formatos como "1º PELOTÃO...", "1º PEL", "1ª CIA" e com prefixo (ex: "A1 - 1º PEL / 1ª CIA,,")
    padrao_cabecalho_pelotao = r'(?:\d+º\s+PELOTÃO|\d+º\s+PEL|\d+ª\s+CIA|[A-Za-z]\d+)\b'
    i = 0
    while i < len(linhas):
        linha = linhas[i].strip()
        
        # Verificar se é cabeçalho de pelotão (ex: "1º PELOTÃO DA 1ª COMPANHIA ou 1º PEL ou 1ª CIA")
        if re.search(padrao_cabecalho_pelotao, linha, re.IGNORECASE):
            # Extrair informações do pelotão
            partes = linha.split(',,')
            pelotao_bruto = partes[0].strip()
            
            # Normalizar diferentes tipos de traço para '-' para facilitar parsing
            pelotao_bruto = re.sub(r'[–—\u2013\u2014]', '-', pelotao_bruto)

            # Se houver o padrão numérico do tipo '1º PEL / 1ª CIA' em qualquer parte, normaliza para forma longa
            match_pel_cia = re.search(r'(\d+)º\s*PEL(?:OTÃO)?\b.*?(\d+)ª\s*CIA', pelotao_bruto, re.IGNORECASE)
            if match_pel_cia:
                pelotao_completo = f"{match_pel_cia.group(1)}º PELOTÃO DA {match_pel_cia.group(2)}ª COMPANHIA"
            else:
                # Cobre casos como 'E1 - ELETROELETRÔNICA - FASE 2' ou simplesmente 'E1'
                pelotao_completo = re.sub(r'\s+', ' ', pelotao_bruto).strip()
            
            # Avançar para a próxima linha (cabeçalho das colunas)
            i += 1
            if i >= len(linhas):
                break
                
            # Linha de cabeçalho das colunas ('ÁREA', 'Nº' ou campos de nota)
            cabecalho = linhas[i].strip()
            campos_nota_validos = ['NOTA', 'PROVA', 'TRAB', 'ROT', 'ESC', 'PADRO']
            if not any(campo in cabecalho.upper() for campo in campos_nota_validos):
                # Se não for cabeçalho, pode ser que o arquivo tenha formato diferente
                continue
            
            i += 1
            
            # Ler dados dos alunos até próximo cabeçalho ou fim do arquivo
            while i < len(linhas):
                linha_dado = linhas[i].strip()

                # Se encontrou novo cabeçalho de pelotão, parar
                if re.search(padrao_cabecalho_pelotao, linha_dado, re.IGNORECASE) and not re.search(r'[A-Za-z]\d+-', linha_dado):
                    break
                
                # Se linha vazia, pular
                if not linha_dado:
                    i += 1
                    continue
                
                # Processar linha de dados
                # Alguns arquivos trazem o número do aluno em duas colunas (cabecalho com 'Nº,,')
                # e outros em uma só (cabecalho com 'Nº,'). O cabeçalho define como ler a linha.
                if 'ÁREA' in cabecalho:
                    partes_dado = linha_dado.split(',', 3)
                    area = partes_dado[0].strip()
                    # Normalizar área conforme mapeamento
                    area = mapeamento_areas.get(area, area)
                    if 'Nº,,' in cabecalho:
                        # numero = partes_dado[1].strip() + partes_dado[2].strip()
                        numero = partes_dado[2].strip()
                        nota_str = partes_dado[3].strip().replace('"', '')
                    else:
                        numero = partes_dado[1].strip()
                        nota_str = partes_dado[2].strip().replace('"', '')
                else:
                    partes_dado = linha_dado.split(',', 2)
                    if 'Nº,,' in cabecalho:
                        # numero = partes_dado[0].strip() + partes_dado[1].strip()
                        numero = partes_dado[1].strip()
                        nota_str = partes_dado[2].replace('"', '').strip()                   
                    else:
                        numero = partes_dado[0].strip()
                        nota_str = partes_dado[1].replace('"', '').strip()
                    
                    # Se não há coluna ÁREA, extrair do prefixo do número do aluno
                    area = extrair_area_do_numero(numero)                   
                
                # Converter nota (vírgula decimal para ponto)
                try:
                    nota = float(nota_str.replace(',', '.'))
                except:
                    nota = None
                
                dados.append({
                    'PELOTÃO': pelotao_completo,
                    'ÁREA': area,
                    'Nº': numero,
                    'NOTA': nota
                })
                
                i += 1
        else:
            i += 1
    
    return pd.DataFrame(dados)


def carregar_dados_ano(caminho_base, anos):
    """
    Carrega todos os dados dos arquivos no formato real da EAMES

    uso: df_todos = carregar_dados_ano(caminho_base, anos)
     - caminho_base: caminho para a pasta que contém as subpastas dos anos
     - anos: lista de anos a serem carregados (ex: [2021, 2022, 2023])
     - retorna: DataFrame com todos os dados combinados
     - imprime o número de registros lidos para cada avaliação e ano, e o total geral
     - lida com arquivos ausentes e formatações inconsistentes, tentando extrair o máximo de dados possível, e imprime mensagens de erro para arquivos problemáticos
     - se nenhum dado for carregado, retorna um DataFrame vazio e imprime uma mensagem de aviso
    """
    print(f"Carregando dados dos anos: {anos}")
    print(f"Caminho base: {caminho_base}\n")
    todos_dados = []
    
    for ano in anos:
        caminho_ano = os.path.join(caminho_base, str(ano))
        
        # Dicionário para armazenar dados do ano
        dados_ano = {}
        
        for avaliacao in ['av1', 'av2', 'trabalho', 'av3', 'av4']:
            arquivo = os.path.join(caminho_ano, f"{avaliacao}.csv")
            if os.path.exists(arquivo):
                df = ler_arquivo_eames(arquivo)
                df['ANO'] = ano
                df['AVALIACAO'] = avaliacao
                todos_dados.append(df)
                print(f"  {f'{avaliacao}/{ano}':<18}: {len(df)} registros")
            else:
                print(f"  {f'{ano}/{avaliacao}.csv':<18}: arquivo ({caminho_ano}) não encontrado")

    # print(f"\nTotal de registros lidos: {sum(len(df) for df in todos_dados)}")
    
    if todos_dados:
        df_completo = pd.concat(todos_dados, ignore_index=True)
        return df_completo
    else:
        return pd.DataFrame()


# ========== CARREGAR TODOS OS ANOS ==========
df_todos = pd.DataFrame()

try:    
    df_todos = carregar_dados_ano(caminho_base, anos)
except Exception as e:
    print(f"Erro ao carregar os dados: {e}")
    df_todos = pd.DataFrame()  # DataFrame vazio para evitar erros posteriores

# Sai do programa se não conseguiu carregar dados
if df_todos.empty:
    print("Nenhum dado carregado. Verifique os arquivos e tente novamente.")
    sys.exit(1)

print(f"\nTotal de registros: {len(df_todos)}")

# ========== PIVOTAR AVALIAÇÕES PARA COLUNAS ==========
# Identificadores únicos para cada aluno
id_cols = ['ANO', 'ÁREA', 'Nº']
avaliacoes_esperadas = ['av1', 'av2', 'trabalho', 'av3', 'av4']

df_base_alunos = df_todos[id_cols].drop_duplicates()
df_notas = df_todos.pivot_table(
    index=id_cols,
    columns='AVALIACAO',
    values='NOTA',
    aggfunc='first'
).reset_index()
df_pivot = df_base_alunos.merge(df_notas, on=id_cols, how='left')

# Garante que o restante do processamento encontre sempre as colunas esperadas,
# mesmo quando algum arquivo de avaliação não existir naquele ano.
for coluna in avaliacoes_esperadas:
    if coluna not in df_pivot.columns:
        df_pivot[coluna] = np.nan

df_todos = df_pivot
print(f"Colunas após pivot: {df_todos.columns.tolist()}")

print(f"\nTotal de dados após pivot: {len(df_todos)}")

# ========== CALCULAR NOTAS FINAIS ==========
df_todos['nf_mat_i'] = (df_todos.get('av1', 0) + df_todos.get('av2', 0) + df_todos.get('trabalho', 0)) / 2
df_todos['nf_mat_ii'] = (df_todos.get('av3', 0) + df_todos.get('av4', 0)) / 2

# ========== IDENTIFICAR DESISTENTES ==========
def identificar_status(row):
    # if pd.isna(row['av1']) and pd.isna(row['av2']) and pd.isna(row['trabalho']) and pd.isna(row['av3']) and pd.isna(row['av4']):
    #     return 'Desistente', 'Antes do início'
    # if pd.notna(row['nf_mat_ii']):
    if pd.notna(row['av4']):
        return 'Concluinte', 'Concluiu'
    elif pd.notna(row['av3']):
        return 'Desistente', 'Durante MAT II'
    elif pd.notna(row['av2']):
        return 'Desistente', 'Durante MAT II'
    elif pd.notna(row['av1']):
        return 'Desistente', 'Durante MAT I'
    # elif pd.notna(row['pre_teste']):
    #     return 'Desistente', 'Antes do início'
    else:
        # return 'Sem dados', 'Sem dados'
        return 'Desistente', 'Antes do início'

df_todos[['status', 'momento_desistencia']] = df_todos.apply(
    identificar_status, axis=1, result_type='expand'
)

# ========== ESTATÍSTICAS DESCRITIVAS ==========
print("\n" + "="*50)
print("ESTATÍSTICAS GERAIS")
print("="*50)

print(f"\nTotal de alunos: {len(df_todos)}")
print(f"Concluintes: {(df_todos['status'] == 'Concluinte').sum()} ({((df_todos['status'] == 'Concluinte').mean()*100):.1f}%)")
print(f"Desistentes: {(df_todos['status'] == 'Desistente').sum()} ({((df_todos['status'] == 'Desistente').mean()*100):.1f}%)")

# print(f"\nMédia do Pré-teste: {df_todos['pre_teste'].mean():.2f}")
print(f"Média geral de MAT I: {df_todos['nf_mat_i'].mean():.2f}")
print(f"Média geral de MAT II: {df_todos['nf_mat_ii'].mean():.2f}")

# ========== CORRELAÇÕES ==========
# Correlação apenas concluintes para evitar viés de desistentes (que tendem a ter notas mais baixas e podem distorcer a relação entre as avaliações)
df_concluintes = df_todos[df_todos['status'] == 'Concluinte']

# MAT I x MAT II
df_corr2 = df_concluintes[['nf_mat_i', 'nf_mat_ii']].dropna()
if len(df_corr2) > 1:
    r_mati_matii, p_mati_matii = stats.pearsonr(df_corr2['nf_mat_i'], df_corr2['nf_mat_ii'])
else:
    r_mati_matii, p_mati_matii = float('nan'), float('nan')

print("\n" + "="*50)
print("CORRELAÇÕES (apenas concluintes)")
print("="*50)
print(f"MAT I × MAT II: r = {r_mati_matii:.3f} (p = {p_mati_matii:.3e})")

# Interpretação dinâmica baseada nos valores calculados
print("\nInterpretação dos valores:")
if not np.isnan(r_mati_matii):
    # Interpretação de r
    if abs(r_mati_matii) >= 0.7:
        força_corr = "FORTE"
    elif abs(r_mati_matii) >= 0.5:
        força_corr = "MODERADA"
    elif abs(r_mati_matii) >= 0.3:
        força_corr = "FRACA"
    else:
        força_corr = "MUITO FRACA"
    
    direcao_corr = "POSITIVA" if r_mati_matii > 0 else "NEGATIVA"
    print(f"  r = {r_mati_matii:.3f}: Correlação {força_corr} e {direcao_corr}")
    
    # Interpretação de p
    if p_mati_matii < 0.001:
        sig = "ALTAMENTE significante (p < 0.001)"
    elif p_mati_matii < 0.01:
        sig = "MUITO significante (p < 0.01)"
    elif p_mati_matii < 0.05:
        sig = "Significante (p < 0.05)"
    else:
        sig = "NÃO significante (p ≥ 0.05)"
    
    print(f"  p = {p_mati_matii:.3e}: {sig}")
    
    # Significado prático da correlação entre MAT I e MAT II
    print("\nSignificado:")
    if r_mati_matii > 0.5 and p_mati_matii < 0.05:
        print("  ✓ Alunos com melhor desempenho em MAT I tendem a ter melhor desempenho em MAT II")
        print("  ✓ Alunos com pior desempenho em MAT I tendem a ter pior desempenho em MAT II")
        print("  ✓ Há uma tendência consistente: os conhecimentos de MAT I reforçam e facilitam o aprendizado em MAT II")
        if p_mati_matii < 0.001:
            print("  ✓ Esta relação é MUITO FORTE e NÃO devida ao acaso (praticamente certa)")
        elif p_mati_matii < 0.01:
            print("  ✓ Esta relação é FORTE e CONFIÁVEL (muito improvável ser por acaso)")
    elif r_mati_matii > 0 and p_mati_matii < 0.05:
        print("  ✓ Existe uma tendência: melhor MAT I associa com melhor MAT II")
        print("  ✓ Mas a relação não é tão clara; há mais variação individual")
    elif p_mati_matii >= 0.05:
        print("  ⚠ A correlação NÃO é estatisticamente significante")
        print("  ⚠ Não há evidência confiável de relação entre MAT I e MAT II")

# if sem_graficos:
#     print("\nExecução concluída sem visualização de gráficos (--sem-graficos).")
#     sys.exit(0)

# try:
#     print(df_pivot.head(200).to_string())
# except Exception:
#     print(df_pivot.head(200))
# sys.exit(0)

# ========== GRÁFICOS ==========
sns.set_style("whitegrid")
sns.set_palette("Set2")

print("\n" + "="*50)
print("GERANDO OS GRÁFICOS")
print("="*50)

print("Gráficos salvos:")
# for i in range(1, 11):
#     print(f"  - grafico{i}_*.png")

# Gráfico 1: Dispersão Pré-teste × MAT I
# plt.figure(figsize=(10, 8))
# sns.scatterplot(data=df_concluintes, x='nf_mat_i', y='nf_mat_ii', 
#                 hue='ÁREA', alpha=0.6, s=50)
# sns.regplot(data=df_concluintes, x='nf_mat_i', y='nf_mat_ii', 
#             scatter=False, color='red', ci=95)
# plt.xlabel('Nota Final - MAT I', fontsize=12)
# plt.ylabel('Nota Final - MAT II', fontsize=12)
# plt.title(f'Correlação MAT I × MAT II\n(r = {r_mati_matii:.2f})', fontsize=14)
# plt.legend(title='Área')
# plt.tight_layout()
# plt.savefig('grafico1_correlacao_mati_matii.png', dpi=300)
# plt.show()

# Gráfico 2: Dispersão MAT I × MAT II
plt.figure(figsize=(10, 8))
sns.scatterplot(data=df_concluintes, x='nf_mat_i', y='nf_mat_ii', 
                # alpha=0.6, s=50)
                hue='ÁREA', alpha=0.6, s=50)
sns.regplot(data=df_concluintes, x='nf_mat_i', y='nf_mat_ii', 
            scatter=False, color='red', ci=95)
plt.xlabel('Nota Final - MAT I', fontsize=12)
plt.ylabel('Nota Final - MAT II', fontsize=12)
plt.title(f'Correlação MAT I × MAT II\n(r = {r_mati_matii:.2f})', fontsize=14)
plt.legend(title='Área')
plt.tight_layout()
plt.savefig('grafico2_correlacao_mati_matii.png', dpi=300)
print(f"  - grafico2_correlacao_mati_matii.png")
if not sem_graficos:
    plt.show()

# sys.exit(0)

# Gráfico 3: Série Temporal - Médias Anuais
medias_anuais = df_todos.groupby('ANO').agg({
    'nf_mat_i': 'mean',
    'nf_mat_ii': 'mean'
}).reset_index()

# try:
#     print(medias_anuais.head(200).to_string())
# except Exception:
#     print(medias_anuais.head(200))
# sys.exit(0)

plt.figure(figsize=(12, 6))
# plt.plot(medias_anuais['ANO'], medias_anuais['pre_teste'], 
#          marker='o', linewidth=2, markersize=8, label='Pré-teste')
plt.plot(medias_anuais['ANO'], medias_anuais['nf_mat_i'], 
         marker='s', linewidth=2, markersize=8, label='MAT I')
plt.plot(medias_anuais['ANO'], medias_anuais['nf_mat_ii'], 
         marker='^', linewidth=2, markersize=8, label='MAT II')
plt.xlabel('Ano', fontsize=12)
plt.ylabel('Nota Média', fontsize=12)
plt.title('Evolução do Desempenho em Matemática', fontsize=14)
plt.legend()
plt.grid(True, alpha=0.3)
plt.xlim(2019, 2026)
plt.tight_layout()
plt.savefig('grafico3_serie_temporal_medias.png', dpi=300)
if not sem_graficos:
    plt.show()
    
print(f"  - grafico3_serie_temporal_medias.png")

# sys.exit(0)

# Gráfico 4: Boxplot MAT I por Ano
plt.figure(figsize=(12, 6))
sns.boxplot(data=df_todos.melt(
    id_vars=['ANO'],
    value_vars=['nf_mat_i', 'nf_mat_ii'],
    var_name='Disciplina',
    value_name='Nota'
).dropna(subset=['Nota']), x='ANO', y='Nota', hue='Disciplina')
plt.xlabel('Ano', fontsize=12)
plt.ylabel('Nota', fontsize=12)
plt.title('Distribuição das Notas de MAT I e MAT II por Ano', fontsize=14)
plt.legend(title='Disciplina')
plt.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('grafico4_boxplot_mati_por_ano.png', dpi=300)
if not sem_graficos:
    plt.show()

print(f"  - grafico4_boxplot_mati_por_ano.png")
# sys.exit(0)

# Gráfico 5: Taxa de Conclusão por Ano
taxa_conclusao = df_todos.groupby('ANO').apply(
    lambda x: (x['status'] == 'Concluinte').mean() * 100
).reset_index(name='taxa_conclusao')

plt.figure(figsize=(10, 6))
bars = plt.bar(taxa_conclusao['ANO'], taxa_conclusao['taxa_conclusao'], 
               color='steelblue', edgecolor='black')
plt.axhline(y=taxa_conclusao['taxa_conclusao'].mean(), 
            color='red', linestyle='--', linewidth=2,
            label=f"Média: {taxa_conclusao['taxa_conclusao'].mean():.1f}%")
plt.xlabel('Ano', fontsize=12)
plt.ylabel('Taxa de Conclusão (%)', fontsize=12)
plt.title('Evolução da Taxa de Conclusão', fontsize=14)
plt.ylim(0, 100)
plt.legend()
plt.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('grafico5_taxa_conclusao.png', dpi=300)
if not sem_graficos:
    plt.show()
print(f"  - grafico5_taxa_conclusao.png")

# Gráfico 6: Momento da Desistência (Barras Empilhadas)
desistencia_por_ano = df_todos[df_todos['status'] == 'Desistente'].groupby(
    ['ANO', 'momento_desistencia']
).size().unstack(fill_value=0)

desistencia_percent = desistencia_por_ano.div(desistencia_por_ano.sum(axis=1), axis=0) * 100

desistencia_percent.plot(kind='bar', stacked=True, figsize=(12, 6))
plt.xlabel('ANO', fontsize=12)
plt.ylabel('Proporção de Desistentes (%)', fontsize=12)
plt.title('Momento da Desistência por Ano', fontsize=14)
plt.legend(title='Momento', bbox_to_anchor=(1.05, 1), loc='upper left')
plt.xticks(rotation=0)
plt.tight_layout()
plt.savefig('grafico6_momento_desistencia.png', dpi=300)
if not sem_graficos:
    plt.show()
print(f"  - grafico6_momento_desistencia.png")

# Gráfico 7: Perfil do Desistente
# plt.figure(figsize=(10, 6))
# sns.boxplot(data=df_todos, x='status', y='nf_mat_ii', 
#             order=['Concluinte', 'Desistente'], palette=['green', 'red'])
# plt.xlabel('Situação do Aluno', fontsize=12)
# plt.ylabel('Nota de MAT II', fontsize=12)
# plt.title('Comparação de MAT II: Concluintes vs Desistentes', fontsize=14)
# plt.tight_layout()
# plt.savefig('grafico7_perfil_desistente.png', dpi=300)
# if not sem_graficos:
#     plt.show()
# print(f"  - grafico7_perfil_desistente.png")

# Gráfico 8: Correlação por Ano
corr_por_ano = df_todos[df_todos['status'] == 'Concluinte'].groupby('ANO').apply(
    lambda x: x['nf_mat_i'].corr(x['nf_mat_ii'])
).reset_index(name='correlacao')

plt.figure(figsize=(10, 6))
plt.bar(corr_por_ano['ANO'], corr_por_ano['correlacao'], 
    color='coral', edgecolor='black')
plt.axhline(y=0.5, color='red', linestyle='--', label='Correlação Moderada')
plt.axhline(y=0.3, color='orange', linestyle=':', label='Correlação Fraca')
plt.xlabel('Ano', fontsize=12)
plt.ylabel('Coeficiente de Correlação (r)', fontsize=12)
plt.title('Evolução da Correlação MAT I × MAT II', fontsize=14)
plt.ylim(0, 1)
plt.legend()
plt.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('grafico8_correlacao_por_ano.png', dpi=300)
if not sem_graficos:
    plt.show()
print(f"  - grafico8_correlacao_por_ano.png")

# Gráfico 9: Taxa de Conclusão por Área
taxa_area_ano = df_todos.groupby(['ANO', 'ÁREA']).apply(
    lambda x: (x['status'] == 'Concluinte').mean() * 100
).reset_index(name='taxa_conclusao')

plt.figure(figsize=(12, 6))
sns.barplot(data=taxa_area_ano, x='ANO', y='taxa_conclusao', hue='ÁREA')
plt.xlabel('Ano', fontsize=12)
plt.ylabel('Taxa de Conclusão (%)', fontsize=12)
plt.title('Taxa de Conclusão por Área e Ano', fontsize=14)
plt.ylim(0, 100)
plt.legend(title='Área')
plt.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('grafico9_conclusao_por_area.png', dpi=300)
if not sem_graficos:
    plt.show()
print(f"  - grafico9_conclusao_por_area.png")

# Gráfico 10: Correlação por Área
corr_por_area = df_todos[df_todos['status'] == 'Concluinte'].groupby('ÁREA').apply(
    lambda x: x['nf_mat_i'].corr(x['nf_mat_ii'])
).reset_index(name='correlacao')

plt.figure(figsize=(8, 6))
plt.bar(corr_por_area['ÁREA'], corr_por_area['correlacao'], 
        color=['#66b3ff', '#99ff99', '#ffcc99'], edgecolor='black')
plt.xlabel('Área', fontsize=12)
plt.ylabel('Coeficiente de Correlação (r)', fontsize=12)
plt.title('Correlação MAT I × MAT II por Área', fontsize=14)
plt.ylim(0, 1)
plt.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('grafico10_correlacao_por_area.png', dpi=300)
if not sem_graficos:
    plt.show()
print(f"  - grafico10_correlacao_por_area.png")

print("\n" + "="*50)
print("ANÁLISE CONCLUÍDA")
print("="*50)