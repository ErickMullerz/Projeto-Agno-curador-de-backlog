# Projeto-Agno-curador-de-backlog
Sistema multiagente em Agno com a API do Gemini e tool calling, que sincroniza a biblioteca da Steam, recomenda jogos e envia promoções pelo Telegram.
# Curador de Backlog e Promoções (Agno)

## Como rodar
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env             # Windows: copy .env.example .env
    # preencha as chaves no .env
    python main.py --demo            # dados de exemplo: só precisa da chave do Gemini
    python main.py                   # biblioteca real: peça "sincronize minha biblioteca"

Perguntas para testar: "Indexe 5 jogos", "Quero algo relaxante, o que jogo?", "O que está no meu backlog?"

## Andamento
- [x] Tool da Steam e banco SQLite
- [x] Agente Bibliotecário com histórico
- [x] RAG com descrições dos jogos (Curador) e Team
- [x] Preços (IsThereAnyDeal), lista de desejos e alerta (`python alerta.py`)
- [x] Telegram (Mensageiro)
- [ ] Google Calendar
- [ ] Memória e confirmação antes de agendar
