# Water & Sewer Network Review Tool

Ferramenta para revisão de cadastros de redes de água e esgotos no AutoCAD.

## Funcionalidades

### 1. Identificação de Elementos Sobrepostos
- Detecta entidades sobrepostas (lines, polylines, points, arcs, circles)
- Funciona mesmo com layers diferentes ou lineweights diferentes
- Permite validação individual antes da exclusão
- Interface similar ao OVERKILL, mas com controle manual
- Classifica sobreposições por tipo: exata, parcial, layers diferentes
- Gera relatórios detalhados com estatísticas

### 2. Correção de Conexões de Endpoints
- Analisa endpoints de linhas e polilinhas
- Verifica se conectam com points de conexão próximos
- Corrige automaticamente as conexões que não se encontram
- Identifica status: conectado, próximo (nearby), desconectado
- Sugere correções baseadas nos points mais próximos
- Modo dry-run para simulação antes de aplicar mudanças
- Gera relatórios com todas as questões encontradas

### 3. Marcação Visual Automática ⭐ NOVO
- **Cria marcações visuais no próprio DXF** para facilitar a localização dos problemas
- Gera círculos ou revision clouds ao redor de cada problema detectado
- Organiza em layers separados:
  - `AUDIT_OVERLAPS`: Marca sobreposições (cores por tipo)
  - `AUDIT_CONNECTIONS`: Marca problemas de conexão
- Cores automáticas:
  - Vermelho: Problemas críticos (sobreposições exatas, conexões desconectadas)
  - Amarelo: Atenção (sobreposições parciais, conexões próximas)
  - Azul claro: Diferentes layers (sobreposições entre layers)
- Tamanho automático baseado na extensão do problema
- Ideal para desenhos grandes com milhares de entidades

## Requisitos

- Python 3.8+
- ezdxf (para trabalhar com arquivos DXF)

## Instalação

```bash
pip install -r requirements.txt
```

## Uso

### Linha de Comando

#### Detectar sobreposições:
```bash
python main.py --input arquivo.dxf --overlap
python main.py -i arquivo.dxf -o -v  # modo verbose
```

#### Analisar conexões:
```bash
python main.py --input arquivo.dxf --connections
python main.py -i arquivo.dxf -c --tolerance 0.01
```

#### Especificar layers de connection points:
```bash
python main.py -i arquivo.dxf -c --connection-layers CONEXOES PONTOS
```

#### Executar todas as análises:
```bash
python main.py --input arquivo.dxf --all
python main.py -i arquivo.dxf -a -o ./relatorios
```

#### Corrigir conexões automaticamente:
```bash
python main.py -i arquivo.dxf -c --fix-connections
python main.py -i arquivo.dxf -c --fix-connections --dry-run  # simula
```

#### Exportar relatórios personalizados:
```bash
python main.py -i arquivo.dxf -o --overlap-report minhas_sobreposicoes.txt
python main.py -i arquivo.dxf -c --connection-report minhas_conexoes.txt
```

#### Marcar problemas visualmente no DXF (NOVO):
```bash
# Marca com círculos coloridos
python marcar_problemas.py rede.dxf

# Marca com revision clouds
python marcar_problemas.py rede.dxf --clouds

# Ajusta tolerância e tamanhos das marcações
python marcar_problemas.py rede.dxf --tolerance 0.05 --overlap-radius 3 --connection-radius 1.5

# Especifica layers de connection points
python marcar_problemas.py rede.dxf --connection-layers CONEXOES PONTOS

# Marca apenas conexões (ignora sobreposições)
python marcar_problemas.py rede.dxf --no-overlaps

# Define nome do arquivo de saída
python marcar_problemas.py rede.dxf --output rede_auditado.dxf
```

### Via Script Python

```python
from overlap_detector import detect_overlaps_from_dxf
from connection_fixer import analyze_connections_from_dxf
from visual_marker import mark_problems_in_dxf

# Detectar sobreposições
detector, groups = detect_overlaps_from_dxf('rede.dxf', tolerance=0.001)
stats = detector.get_overlap_statistics()
print(f"Grupos sobrepostos: {stats['total_groups']}")

# Analisar conexões
analyzer, issues = analyze_connections_from_dxf(
    'rede.dxf',
    connection_tolerance=0.01,
    connection_point_layers=['CONEXOES']
)
stats = analyzer.get_connection_statistics()
print(f"Taxa de conexão: {stats['connection_rate']:.2%}")

# Corrigir conexões
fixes, unfixable = analyzer.fix_all_connections(auto_snap=True, dry_run=False)
print(f"Correções aplicadas: {len(fixes)}")

# Exportar relatórios
detector.export_report('relatorio_overlaps.txt')
analyzer.export_report('relatorio_conexoes.txt')

# Marcar problemas visualmente no DXF (NOVO)
mark_problems_in_dxf(
    input_dxf_path='rede.dxf',
    output_dxf_path='rede_marcado.dxf',
    overlap_groups=groups,
    connection_issues=issues,
    create_clouds=False  # True para revision clouds
)
```

### Teste Rápido

```bash
python test_tool.py
```

## Estrutura do Projeto

```
/workspace
├── main.py                 # Ponto de entrada principal
├── cad_entities.py         # Classes de entidades CAD (Line, Polyline, Point, etc.)
├── overlap_detector.py     # Módulo de detecção de sobreposições
├── connection_fixer.py     # Módulo de correção de conexões
├── visual_marker.py        # Módulo de marcação visual (NOVO)
├── marcar_problemas.py     # Script CLI para marcar problemas (NOVO)
├── test_tool.py            # Script de teste com exemplos
├── requirements.txt        # Dependências
└── README.md              # Este arquivo
```

## Módulos

### cad_entities.py
Define as classes fundamentais:
- `Point3D`: Ponto 3D com operações geométricas
- `CadEntity`: Classe base para entidades
- `Line`, `Polyline`, `Point`, `Arc`, `Circle`: Tipos de entidades
- Funções de detecção de sobreposição entre tipos diferentes

### overlap_detector.py
Detecta elementos sobrepostos:
- Indexamento espacial para busca eficiente
- Detecção entre diferentes tipos de entidades
- Classificação por tipo de sobreposição
- Cálculo de confiança na detecção
- Exportação de relatórios detalhados

### connection_fixer.py
Analisa e corrige conexões:
- Identificação de endpoints em lines e polylines
- Busca de connection points próximos
- Classificação: connected, nearby, disconnected
- Correção automática com snap aos points
- Relatórios com sugestões de correção

### visual_marker.py (NOVO)
Cria marcações visuais em arquivos DXF:
- Gera círculos ou revision clouds ao redor de problemas
- Organiza em layers separados (AUDIT_OVERLAPS, AUDIT_CONNECTIONS)
- Cores automáticas baseadas no tipo/severidade do problema
- Tamanhos adaptativos baseados na extensão do problema
- Exporta DXF marcado pronto para visualização no AutoCAD

## Formato dos Relatórios

Os relatórios incluem:
- Estatísticas gerais
- Contagem por tipo de problema
- Detalhamento de cada entidade/problem
- Coordenadas e distâncias
- Sugestões de correção

## Tolerâncias

- **Overlap tolerance**: Distância para considerar sobreposição (padrão: 0.001)
- **Connection tolerance**: Distância para considerar conectado (padrão: 0.001)
- **Nearby tolerance**: 10x a connection tolerance para alertas

## Notas

- A ferramenta trabalha com arquivos DXF
- Entidades em layers diferentes são detectadas como sobrepostas
- A correção de conexões move endpoints para os points mais próximos
- Use `--dry-run` para simular correções antes de aplicar