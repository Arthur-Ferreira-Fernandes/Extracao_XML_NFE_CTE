import os
import xml.etree.ElementTree as ET
import pandas as pd
from multiprocessing import Pool, cpu_count
from tqdm import tqdm

def formatar_data(data_iso):
    try:
        if len(data_iso) >= 10:
            ano, mes, dia = data_iso[:10].split("-")
            return f"{dia}/{mes}/{ano}"
    except:
        pass
    return ""

def formatar_cnpj_cpf(valor):
    if not valor:
        return ""
    valor = ''.join(filter(str.isdigit, valor))
    if len(valor) == 11:
        return f"{valor[:3]}.{valor[3:6]}.{valor[6:9]}-{valor[9:]}"
    elif len(valor) == 14:
        return f"{valor[:2]}.{valor[2:5]}.{valor[5:8]}/{valor[8:12]}-{valor[12:]}"
    return valor

def get_text_safe(element, tag, ns):
    try:
        el = element.find(tag, ns)
        return el.text if el is not None else ''
    except:
        return ''

def extrair_nfe(root):
    ns = {'nfe': 'http://www.portalfiscal.inf.br/nfe'}
    ide = root.find('.//nfe:ide', ns)
    emit = root.find('.//nfe:emit', ns)
    dest = root.find('.//nfe:dest', ns)
    total = root.find('.//nfe:ICMSTot', ns)
    prot = root.find('.//nfe:protNFe/nfe:infProt', ns)

    nnf = get_text_safe(ide, 'nfe:nNF', ns)
    dhEmi = formatar_data(get_text_safe(ide, 'nfe:dhEmi', ns))
    chave = get_text_safe(prot, 'nfe:chNFe', ns)
    numero_autorizacao = get_text_safe(prot, 'nfe:nProt', ns)
    valor_nominal = get_text_safe(total, 'nfe:vNF', ns)

    cnpj_cedente = formatar_cnpj_cpf(get_text_safe(emit, 'nfe:CNPJ', ns))
    nome_cedente = get_text_safe(emit, 'nfe:xNome', ns)

    cpf_cnpj_sacado = get_text_safe(dest, 'nfe:CNPJ', ns)
    if not cpf_cnpj_sacado:
        cpf_cnpj_sacado = get_text_safe(dest, 'nfe:CPF', ns)
    cpf_cnpj_sacado = formatar_cnpj_cpf(cpf_cnpj_sacado)

    nome_sacado = get_text_safe(dest, 'nfe:xNome', ns)

    duplicatas = root.findall('.//nfe:cobr/nfe:dup', ns)
    dados = []

    if duplicatas:
        for dup in duplicatas:
            numero_dup = get_text_safe(dup, 'nfe:nDup', ns)
            vencimento = formatar_data(get_text_safe(dup, 'nfe:dVenc', ns))
            valor_dup = get_text_safe(dup, 'nfe:vDup', ns)

            dados.append({
                'Tipo': 'NFe',
                'Número': nnf,
                'Chave': chave,
                'Data de Emissão': dhEmi,
                'Data de Vencimento': vencimento,
                'Número da Duplicata': numero_dup,
                'Valor da Duplicata': valor_dup,
                'Valor Nominal': valor_nominal,
                'CPF/CNPJ Sacado': cpf_cnpj_sacado,
                'Nome Sacado': nome_sacado,
                'CNPJ Cedente': cnpj_cedente,
                'Nome Cedente': nome_cedente,
                'Número de Autorização': numero_autorizacao
            })
    else:
        dados.append({
            'Tipo': 'NFe',
            'Número': nnf,
            'Chave': chave,
            'Data de Emissão': dhEmi,
            'Data de Vencimento': '',
            'Número da Duplicata': '',
            'Valor da Duplicata': '',
            'Valor Nominal': valor_nominal,
            'CPF/CNPJ Sacado': cpf_cnpj_sacado,
            'Nome Sacado': nome_sacado,
            'CNPJ Cedente': cnpj_cedente,
            'Nome Cedente': nome_cedente,
            'Número de Autorização': numero_autorizacao
        })

    return dados

def extrair_cte(root):
    ns = {'cte': 'http://www.portalfiscal.inf.br/cte'}
    ide = root.find('.//cte:ide', ns)
    emit = root.find('.//cte:emit', ns)
    rem = root.find('.//cte:rem', ns)
    dest = root.find('.//cte:dest', ns)
    vPrest = root.find('.//cte:vPrest', ns)
    prot = root.find('.//cte:protCTe/cte:infProt', ns)

    numero_cte = get_text_safe(ide, 'cte:nCT', ns)
    data_emissao = formatar_data(get_text_safe(ide, 'cte:dhEmi', ns))
    chave = get_text_safe(prot, 'cte:chCTe', ns)
    numero_autorizacao = get_text_safe(prot, 'cte:nProt', ns)

    cnpj_emit = formatar_cnpj_cpf(get_text_safe(emit, 'cte:CNPJ', ns))
    nome_emit = get_text_safe(emit, 'cte:xNome', ns)

    cnpj_rem = formatar_cnpj_cpf(get_text_safe(rem, 'cte:CNPJ', ns))
    nome_rem = get_text_safe(rem, 'cte:xNome', ns)

    cnpj_dest = formatar_cnpj_cpf(get_text_safe(dest, 'cte:CNPJ', ns))
    nome_dest = get_text_safe(dest, 'cte:xNome', ns)

    valor_total = get_text_safe(vPrest, 'cte:vTPrest', ns)

    return [{
        'Tipo': 'CTe',
        'Número': numero_cte,
        'Chave': chave,
        'Data de Emissão': data_emissao,
        'Data de Vencimento': '',
        'Número da Duplicata': '',
        'Valor da Duplicata': '',
        'Valor Nominal': valor_total,
        'CPF/CNPJ Sacado': cnpj_dest,
        'Nome Sacado': nome_dest,
        'CNPJ Cedente': cnpj_emit,
        'Nome Cedente': nome_emit,
        'Número de Autorização': numero_autorizacao
    }]

def identificar_tipo(root):
    tag = root.tag.lower()
    if "nfe" in tag:
        return "nfe"
    if "cte" in tag:
        return "cte"
    return "desconhecido"

def processar_xml(xml_path):
    if "nfse" in xml_path.lower():
        return None
    try:
        tree = ET.parse(xml_path)
        root = tree.getroot()
        tipo = identificar_tipo(root)
        if tipo == "nfe":
            return extrair_nfe(root)
        elif tipo == "cte":
            return extrair_cte(root)
        return None
    except:
        return None

def processar_pasta(pasta_xml):
    arquivos = [
        os.path.join(pasta_xml, f)
        for f in os.listdir(pasta_xml)
        if f.lower().endswith('.xml')
    ]
    with Pool(processes=cpu_count()) as pool:
        resultados = list(tqdm(pool.imap(processar_xml, arquivos),
                               total=len(arquivos),
                               desc="Processando XMLs"))
    resultados = [r for r in resultados if r is not None]
    dados_achatados = [item for sublist in resultados for item in sublist]
    return pd.DataFrame(dados_achatados)

if __name__ == "__main__":
    pasta = r""
    df = processar_pasta(pasta)
    df.to_excel(
        r"",
        index=False
    )
    print("Arquivo criado com sucesso!")