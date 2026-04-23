"""
Script de teste para demonstrar as funcionalidades da ferramenta.
Cria um arquivo DXF de exemplo e executa as análises.
"""

import os
import sys

# Adiciona o diretório do script ao PATH para encontrar os módulos
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)


def create_test_dxf():
    """Cria um arquivo DXF de teste com elementos sobrepostos e conexões problemáticas."""
    try:
        import ezdxf
    except ImportError:
        print("ezdxf não instalado. Instalando...")
        os.system("pip install ezdxf")
        import ezdxf
    
    # Cria novo documento DXF
    doc = ezdxf.new()
    msp = doc.modelspace()
    
    # Adiciona layers
    doc.layers.add('AGUA')
    doc.layers.add('ESGOTO')
    doc.layers.add('CONEXOES')
    doc.layers.add('DUPLICADAS')
    
    # === CRIA ELEMENTOS SOBREPOSTOS ===
    
    # Linha 1 - normal
    msp.add_line((0, 0), (10, 0), dxfattribs={'layer': 'AGUA'})
    
    # Linha 2 - sobreposta exatamente na mesma posição (duplicata)
    msp.add_line((0, 0), (10, 0), dxfattribs={'layer': 'DUPLICADAS'})
    
    # Linha 3 - sobreposta parcialmente
    msp.add_line((5, 0), (15, 0), dxfattribs={'layer': 'AGUA'})
    
    # Polilinha 1
    msp.add_lwpolyline([(0, 5), (10, 5), (10, 10)], dxfattribs={'layer': 'ESGOTO'})
    
    # Polilinha 2 - sobreposta (mesmos pontos)
    msp.add_lwpolyline([(0, 5), (10, 5), (10, 10)], dxfattribs={'layer': 'DUPLICADAS'})
    
    # Círculo 1
    msp.add_circle((20, 20), 5, dxfattribs={'layer': 'AGUA'})
    
    # Círculo 2 - sobreposto (mesmo centro e raio, layer diferente)
    msp.add_circle((20, 20), 5, dxfattribs={'layer': 'DUPLICADAS'})
    
    # Arco 1
    msp.add_arc((30, 30), 3, start_angle=0, end_angle=90, dxfattribs={'layer': 'ESGOTO'})
    
    # Arco 2 - sobreposto
    msp.add_arc((30, 30), 3, start_angle=0, end_angle=90, dxfattribs={'layer': 'DUPLICADAS'})
    
    # Point sobreposto
    msp.add_point((50, 50), dxfattribs={'layer': 'CONEXOES'})
    msp.add_point((50, 50), dxfattribs={'layer': 'DUPLICADAS'})
    
    # === CRIA REDE COM CONEXÕES PROBLEMÁTICAS ===
    
    # Connection points (representam conexões da rede)
    msp.add_point((100, 100), dxfattribs={'layer': 'CONEXOES'})
    msp.add_point((110, 100), dxfattribs={'layer': 'CONEXOES'})
    msp.add_point((110, 110), dxfattribs={'layer': 'CONEXOES'})
    msp.add_point((100, 110), dxfattribs={'layer': 'CONEXOES'})
    
    # Linha conectada corretamente
    msp.add_line((100, 100), (110, 100), dxfattribs={'layer': 'AGUA'})
    
    # Linha com endpoint desconectado (deveria conectar em (110, 100))
    msp.add_line((110, 100), (109.95, 109.95), dxfattribs={'layer': 'AGUA'})
    
    # Linha com ambos endpoints desconectados
    msp.add_line((100.1, 110.1), (110.1, 110.1), dxfattribs={'layer': 'ESGOTO'})
    
    # Polilinha com endpoint desconectado
    msp.add_lwpolyline([(100, 100), (105, 105), (109.9, 109.9)], dxfattribs={'layer': 'AGUA'})
    
    # Salva arquivo
    output_path = os.path.join(os.path.dirname(__file__), 'test_network.dxf')
    doc.saveas(output_path)
    print(f"DXF de teste criado: {output_path}")
    
    return output_path


def run_tests():
    """Executa testes das funcionalidades."""
    print("=" * 60)
    print("TESTE DA FERRAMENTA DE REVISÃO DE REDES")
    print("=" * 60)
    
    # Cria DXF de teste
    test_file = create_test_dxf()
    
    if not test_file or not os.path.exists(test_file):
        print("ERRO: Não foi possível criar arquivo de teste")
        return False
    
    # Testa detecção de sobreposições
    print("\n" + "=" * 60)
    print("TESTE 1: Detecção de Sobreposições")
    print("=" * 60)
    
    from overlap_detector import detect_overlaps_from_dxf
    
    detector, groups = detect_overlaps_from_dxf(test_file, tolerance=0.01)
    stats = detector.get_overlap_statistics()
    
    print(f"\nGrupos sobrepostos encontrados: {stats['total_groups']}")
    print(f"Entidades envolvidas: {stats['total_overlapping_entities']}")
    print(f"\nPor tipo:")
    for overlap_type, count in stats['by_type'].items():
        print(f"  {overlap_type}: {count}")
    
    # Exporta relatório
    report_path = test_file.replace('.dxf', '_overlap_report.txt')
    detector.export_report(report_path)
    print(f"\nRelatório salvo: {report_path}")
    
    # Testa análise de conexões
    print("\n" + "=" * 60)
    print("TESTE 2: Análise de Conexões")
    print("=" * 60)
    
    from connection_fixer import analyze_connections_from_dxf, ConnectionStatus
    
    analyzer, issues = analyze_connections_from_dxf(
        test_file, 
        connection_tolerance=0.01,
        connection_point_layers=['CONEXOES']
    )
    
    stats = analyzer.get_connection_statistics()
    
    print(f"\nTotal de endpoints: {stats['total_endpoints']}")
    print(f"Conectados: {stats['connected']}")
    print(f"Desconectados: {stats['disconnected']}")
    print(f"Próximos (nearby): {stats['nearby']}")
    print(f"Taxa de conexão: {stats['connection_rate']:.2%}")
    
    # Mostra detalhes dos problemas
    print(f"\nProblemas encontrados ({len(issues)}):")
    for i, issue in enumerate(issues[:5], 1):
        entity_info = f"{issue.entity.entity_type.value}" if issue.entity else "N/A"
        print(f"  {i}. {entity_info} - {issue.status.value} (dist: {issue.distance:.4f})")
    
    # Testa correção automática (dry-run)
    print("\n" + "=" * 60)
    print("TESTE 3: Correção Automática (Simulação)")
    print("=" * 60)
    
    fixes, unfixable = analyzer.fix_all_connections(auto_snap=True, dry_run=True)
    
    print(f"\nCorreções simuladas: {len(fixes)}")
    print(f"Issues não corrigíveis: {len(unfixable)}")
    
    if fixes:
        print("\nPrimeiras correções simuladas:")
        for i, fix in enumerate(fixes[:5], 1):
            print(f"  {i}. ({fix.original_position.x:.3f}, {fix.original_position.y:.3f}) -> "
                  f"({fix.new_position.x:.3f}, {fix.new_position.y:.3f})")
    
    # Exporta relatório de conexões
    conn_report_path = test_file.replace('.dxf', '_connection_report.txt')
    analyzer.export_report(conn_report_path)
    print(f"\nRelatório de conexões salvo: {conn_report_path}")
    
    # Testa marcação visual
    print("\n" + "=" * 60)
    print("TESTE 4: Marcação Visual dos Problemas")
    print("=" * 60)
    
    from visual_marker import mark_problems_in_dxf
    
    marked_output = test_file.replace('.dxf', '_marked.dxf')
    
    total_marks = mark_problems_in_dxf(
        input_dxf_path=test_file,
        output_dxf_path=marked_output,
        overlap_groups=groups,
        connection_issues=issues,
        overlap_radius=2.0,
        connection_radius=1.0,
        create_clouds=False  # Use True para revision clouds em vez de círculos
    )
    
    print(f"\nTotal de marcações criadas: {total_marks}")
    print(f"DXF com marcações salvo: {marked_output}")
    print("\nDica: Abra o arquivo _marked.dxf no AutoCAD e:")
    print("  - Layers AUDIT_OVERLAPS mostram sobreposições (vermelho/amarelo/azul)")
    print("  - Layers AUDIT_CONNECTIONS mostram problemas de conexão (vermelho/amarelo)")
    print("  - Desligue layers desnecessários para melhor visualização")
    
    print("\n" + "=" * 60)
    print("TODOS OS TESTES FORAM EXECUTADOS COM SUCESSO!")
    print("=" * 60)
    
    return True


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)
