from fpdf import FPDF
from datetime import datetime

class OrcamentoPDF(FPDF):
    def __init__(self, logo_path=None, cor_principal=(0, 102, 204)):
        super().__init__()
        self.logo_path = logo_path
        self.cor_principal = cor_principal

    def header(self):
        if self.logo_path:
            try:
                self.image(self.logo_path, 10, 8, 30)
            except Exception as e:
                print(f"Erro ao carregar logo: {e}")
                
        self.set_font("Arial", "B", 16)
        self.set_text_color(33, 37, 41)
        self.cell(0, 10, "ORÇAMENTO DE SERVIÇOS", ln=True, align="C")
        self.ln(10)
        
    def footer(self):
        self.set_y(-15)
        self.set_font("Arial", "I", 8)
        self.set_text_color(128)
        self.cell(0, 10, f"Página {self.page_no()} - Gerado automaticamente por Orçamento Pro", align="C")

def gerar_orcamento(dados):
    pdf = OrcamentoPDF(
        logo_path=dados.get('logo_path'), 
        cor_principal=dados.get('cor_principal', (0, 102, 204))
    )
    pdf.add_page()
    
    r, g, b = pdf.cor_principal
    
    # Informações do Profissional
    pdf.set_font("Arial", "B", 12)
    pdf.cell(0, 10, f"Prestador: {dados['prestador_nome']}", ln=True)
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 5, f"Contato: {dados['prestador_contato']}", ln=True)
    pdf.ln(5)
    
    # Linha divisória
    pdf.set_draw_color(r, g, b)
    pdf.line(10, pdf.get_y(), 200, pdf.get_y())
    pdf.set_draw_color(0, 0, 0)
    pdf.ln(5)
    
    # Informações do Cliente e Data
    pdf.set_font("Arial", "B", 11)
    pdf.cell(100, 10, f"Cliente: {dados['cliente_nome']}", ln=False)
    pdf.set_font("Arial", "", 10)
    pdf.cell(0, 10, f"Data: {datetime.now().strftime('%d/%m/%Y')}", ln=True, align="R")
    pdf.ln(5)
    
    # Tabela de Itens (Atualizada com Preço Unitário)
    pdf.set_fill_color(240, 240, 240)
    pdf.set_font("Arial", "B", 10)
    # A largura total é 190. Dividido em: 85 (Desc) + 20 (Qtd) + 40 (Unit) + 45 (Subtotal)
    pdf.cell(85, 10, "Descrição do Serviço/Item", border=1, fill=True)
    pdf.cell(20, 10, "Qtd", border=1, fill=True, align="C")
    pdf.cell(40, 10, "Preço Unit.", border=1, fill=True, align="C")
    pdf.cell(45, 10, "Subtotal", border=1, fill=True, align="C")
    pdf.ln()
    
    pdf.set_font("Arial", "", 10)
    total_bruto = 0
    for item in dados['itens']:
        # Corta a descrição se for muito longa para não quebrar a tabela do PDF
        desc = item['descricao'][:42] + "..." if len(item['descricao']) > 42 else item['descricao']
        
        pdf.cell(85, 10, desc, border=1)
        pdf.cell(20, 10, str(item['qtd']), border=1, align="C")
        pdf.cell(40, 10, f"R$ {item['preco']:.2f}", border=1, align="C")
        
        subtotal_item = item['preco'] * item['qtd']
        pdf.cell(45, 10, f"R$ {subtotal_item:.2f}", border=1, align="R")
        pdf.ln()
        total_bruto += subtotal_item
        
    # Cálculos de Desconto
    desconto_perc = dados.get('desconto', 0)
    valor_desconto = total_bruto * (desconto_perc / 100)
    total_liquido = total_bruto - valor_desconto

    pdf.ln(5)
    
    if desconto_perc > 0:
        pdf.set_font("Arial", "", 11)
        pdf.cell(150, 10, "SUBTOTAL:", border=0, align="R")
        pdf.cell(40, 10, f"R$ {total_bruto:.2f}", border=0, align="R", ln=True)
        
        pdf.set_text_color(204, 0, 0)
        pdf.cell(150, 10, f"DESCONTO ({desconto_perc}%):", border=0, align="R")
        pdf.cell(40, 10, f"- R$ {valor_desconto:.2f}", border=0, align="R", ln=True)

    # Total Final
    pdf.set_font("Arial", "B", 12)
    pdf.set_text_color(r, g, b)
    pdf.cell(150, 10, "TOTAL DO ORÇAMENTO:", border=0, align="R")
    pdf.cell(40, 10, f"R$ {total_liquido:.2f}", border=0, align="R")
    pdf.ln(15)
    
    # Condições e Validade
    pdf.set_text_color(0)
    pdf.set_font("Arial", "B", 10)
    pdf.cell(0, 10, "CONDIÇÕES GERAIS:", ln=True)
    pdf.set_font("Arial", "", 9)
    pdf.multi_cell(0, 5, f"1. Validade deste orçamento: {dados.get('validade', '7 dias')}.\n"
                         f"2. Prazo estimado de execução: {dados.get('prazo', 'A combinar')}.\n"
                         f"3. Forma de pagamento: {dados.get('pagamento', 'A combinar')}.\n"
                         "4. Garantia de 90 dias sobre a mão de obra conforme CDC.")
    
    nome_arquivo = f"orcamento_{dados['cliente_nome'].replace(' ', '_')}.pdf"
    pdf.output(nome_arquivo)
    return nome_arquivo