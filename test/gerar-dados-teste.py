import pandas as pd
import numpy as np
import re

def processar_arquivos_por_ano(caminho_base, anos):
    """
    Processa todos os arquivos de um diretório organizado por ano
    """
    
    todos_dados = []
    
    for ano in anos:
        caminho_ano = os.path.join(caminho_base, str(ano))
        if not os.path.exists(caminho_ano):
            print(f"Pasta não encontrada: {caminho_ano}")
            continue
        
        # Procurar arquivos de cada avaliação
        avaliacoes = ['pre_teste', 'av1', 'av2', 'trabalho', 'av3', 'av4']
        
        for avaliacao in avaliacoes:
            arquivo = os.path.join(caminho_ano, f"{avaliacao}.csv")
            if os.path.exists(arquivo):
                print(f"Lendo {arquivo}...")
                df = ler_arquivo_eames(arquivo)
                df['ANO'] = ano
                df['AVALIACAO'] = avaliacao
                todos_dados.append(df)
            else:
                print(f"Arquivo não encontrado: {arquivo}")
    
    if todos_dados:
        return pd.concat(todos_dados, ignore_index=True)
    else:
        return pd.DataFrame()


def pivotar_dados_por_aluno(df):
    """
    Transforma dados de avaliações em uma linha por aluno
    """
    
    # Pivotar para ter uma coluna por avaliação
    df_pivot = df.pivot_table(
        index=['ANO', 'PELOTÃO', 'INSTRUTOR', 'ÁREA', 'Nº', 'NOME'],
        columns='AVALIACAO',
        values='NOTA'
    ).reset_index()
    
    return df_pivot


def gerar_dados_teste_formato_real(caminho_saida="../dados_eames"):
    """
    Gera dados de teste no formato real da EAMES
    """
    
    import os
    
    # Parâmetros (mesmos do script anterior)
    np.random.seed(42)
    
    anos = [2020, 2021, 2022, 2023, 2024, 2025]
    areas = ['A', 'M', 'E']
    nomes_areas = {'A': 'Apoio', 'M': 'Mecanica', 'E': 'Eletroeletronica'}
    
    # Nomes de pelotões e instrutores
    pelotoes_instrutores = [
        ('1º PELOTÃO DA 1ª COMPANHIA', 'WELLINGTON'),
        ('2º PELOTÃO DA 1ª COMPANHIA', 'CARLOS'),
        ('3º PELOTÃO DA 1ª COMPANHIA', 'GERALDO BULL'),
        ('4º PELOTÃO DA 1ª COMPANHIA', 'MARCOS'),
    ]
    
    alunos_por_ano = {
        2020: 48, 2021: 45, 2022: 52, 2023: 55, 2024: 58, 2025: 60
    }
    
    # Parâmetros de desempenho (mesmos)
    parametros_area = {
        'A': {'pre_teste_mean': 7.2, 'pre_teste_std': 1.3, 'fator_mati': 1.05, 'fator_matii': 1.05, 'evasao_base': 0.10},
        'M': {'pre_teste_mean': 6.5, 'pre_teste_std': 1.5, 'fator_mati': 1.00, 'fator_matii': 1.00, 'evasao_base': 0.18},
        'E': {'pre_teste_mean': 5.8, 'pre_teste_std': 1.7, 'fator_mati': 0.92, 'fator_matii': 0.92, 'evasao_base': 0.28}
    }

    # Parâmetros de impacto da pandemia por ano
    # 2020: início da pandemia (ensino remoto emergencial)
    # 2021: continuidade do remoto
    # 2022: retorno gradual
    # 2023: estabilização
    # 2024-2025: normalização    
    impacto_pandemia = {
        2020: {'pre_teste_offset': -0.8, 'dificuldade_mati': -0.8, 'dificuldade_matii': -1.0, 'evasao_mult': 1.8},
        2021: {'pre_teste_offset': -0.5, 'dificuldade_mati': -0.5, 'dificuldade_matii': -0.7, 'evasao_mult': 1.5},
        2022: {'pre_teste_offset': -0.2, 'dificuldade_mati': -0.3, 'dificuldade_matii': -0.3, 'evasao_mult': 1.2},
        2023: {'pre_teste_offset': 0.0, 'dificuldade_mati': -0.1, 'dificuldade_matii': -0.1, 'evasao_mult': 1.0},
        2024: {'pre_teste_offset': 0.1, 'dificuldade_mati': 0.0, 'dificuldade_matii': 0.0, 'evasao_mult': 0.95},
        2025: {'pre_teste_offset': 0.2, 'dificuldade_mati': 0.1, 'dificuldade_matii': 0.1, 'evasao_mult': 0.92}
    }
    
    def gerar_matricula(ano, indice):
        ano_curto = str(ano)[-2:]
        return f"{ano_curto}-{indice:03d}"
    
    def gerar_nota(media, desvio):
        nota = np.random.normal(media, desvio)
        return np.clip(round(nota, 1), 0, 10)
    
    def formatar_nota_csv(nota):
        """Formata nota com vírgula decimal para CSV"""
        if nota is None or np.isnan(nota):
            return ''
        return f'"{str(nota).replace(".", ",")}"'
    
    def gerar_arquivo_avaliacao(ano, avaliacao, dados_alunos, caminho_saida):
        """Gera arquivo CSV no formato real da EAMES"""
        
        caminho_ano = os.path.join(caminho_saida, str(ano))
        os.makedirs(caminho_ano, exist_ok=True)
        
        with open(os.path.join(caminho_ano, f"{avaliacao}.csv"), 'w', encoding='utf-8') as f:
            
            # Agrupar por pelotão
            for pelotao_nome, instrutor in pelotoes_instrutores:
                alunos_pelotao = dados_alunos[
                    (dados_alunos['PELOTÃO'] == pelotao_nome) & 
                    (dados_alunos['ANO'] == ano)
                ]
                
                if len(alunos_pelotao) == 0:
                    continue
                
                # Escrever cabeçalho do pelotão
                f.write(f"{pelotao_nome},,INST. / PROF.,{instrutor}\n")
                
                # Escrever cabeçalho das colunas
                f.write("ÁREA,Nº,NOME,NOTA\n")
                
                # Escrever dados dos alunos
                for _, aluno in alunos_pelotao.iterrows():
                    nota = aluno[avaliacao]
                    linha = f"{aluno['ÁREA']},{aluno['Nº']},{aluno['NOME']},{formatar_nota_csv(nota)}\n"
                    f.write(linha)
    
    # Gerar dados para cada ano
    for ano in anos:
        print(f"Gerando dados para {ano}...")
        num_alunos = alunos_por_ano[ano]
        impacto = impacto_pandemia[ano]
        
        dados_ano = []
        
        # Distribuição por área
        alunos_por_area = {
            'A': int(num_alunos * 0.25),
            'M': int(num_alunos * 0.45),
            'E': int(num_alunos * 0.30)
        }
        alunos_por_area['M'] += num_alunos - sum(alunos_por_area.values())
        
        contador = 0
        for area, qtd in alunos_por_area.items():
            params = parametros_area[area]
            
            for i in range(qtd):
                contador += 1
                matricula = gerar_matricula(ano, contador)
                nome = f"{nomes_areas[area]}_{ano}_{contador:03d}"
                
                # Atribuir pelotão (distribuição igualitária)
                idx_pelotao = (contador - 1) % len(pelotoes_instrutores)
                pelotao_nome, instrutor = pelotoes_instrutores[idx_pelotao]
                
                # Gerar notas
                pre_teste = gerar_nota(
                    params['pre_teste_mean'] + impacto['pre_teste_offset'],
                    params['pre_teste_std']
                )
                
                # MAT I
                base_mati = 4.5 + (pre_teste * 0.35) + impacto['dificuldade_mati']
                base_mati *= params['fator_mati']
                base_mati = np.clip(base_mati, 2, 9.5)
                
                av1 = gerar_nota(base_mati + 0.6, 1.2)
                av2 = gerar_nota(base_mati - 0.4, 1.4)
                trabalho = gerar_nota(base_mati + 0.9, 1.0)
                
                nf_mati = (av1 + av2 + trabalho) / 3
                
                # Evasão
                prob_evasao = params['evasao_base'] * impacto['evasao_mult']
                if nf_mati < 5:
                    prob_evasao *= 1.6
                elif nf_mati < 6.5:
                    prob_evasao *= 1.2
                elif nf_mati > 8:
                    prob_evasao *= 0.5
                prob_evasao = np.clip(prob_evasao, 0.05, 0.65)
                
                evadiu = np.random.random() < prob_evasao
                
                # MAT II
                if not evadiu:
                    base_matii = 4.0 + (nf_mati * 0.45) + impacto['dificuldade_matii']
                    base_matii *= params['fator_matii']
                    base_matii = np.clip(base_matii, 2, 9.5)
                    av3 = gerar_nota(base_matii, 1.3)
                    av4 = gerar_nota(base_matii + 0.3, 1.2)
                else:
                    av3 = None
                    av4 = None
                
                dados_ano.append({
                    'ANO': ano,
                    'PELOTÃO': pelotao_nome,
                    'INSTRUTOR': instrutor,
                    'ÁREA': area,
                    'Nº': matricula,
                    'NOME': nome,
                    'pre_teste': pre_teste,
                    'av1': av1,
                    'av2': av2,
                    'trabalho': trabalho,
                    'av3': av3,
                    'av4': av4,
                    'nf_mati': round(nf_mati, 2),
                    'status': 'Concluinte' if not evadiu else 'Desistente'
                })
        
        df_ano = pd.DataFrame(dados_ano)
        
        # Gerar arquivos para cada avaliação
        for avaliacao in ['pre_teste', 'av1', 'av2', 'trabalho', 'av3', 'av4']:
            gerar_arquivo_avaliacao(ano, avaliacao, df_ano, caminho_saida)
        
        print(f"  Ano {ano}: {len(df_ano)} alunos gerados")
        
        # Estatísticas
        concluintes = (df_ano['status'] == 'Concluinte').sum()
        print(f"    Concluintes: {concluintes} ({concluintes/len(df_ano)*100:.1f}%)")
        print(f"    Média pré-teste: {df_ano['pre_teste'].mean():.2f}")
        print(f"    Média MAT I: {df_ano['nf_mati'].mean():.2f}")
    
    print("\nDados gerados em:", os.path.abspath(caminho_saida))


# ========== EXECUTAR ==========
if __name__ == "__main__":
    gerar_dados_teste_formato_real("../dados_eames")