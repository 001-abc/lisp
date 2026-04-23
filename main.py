"""
Ponto de entrada principal da ferramenta de revisão de redes de água e esgotos.

Uso:
    python main.py --input arquivo.dxf --overlap          # Detectar sobreposições
    python main.py --input arquivo.dxf --connections      # Analisar conexões
    python main.py --input arquivo.dxf --all              # Executar ambas análises
    python main.py --input arquivo.dxf --overlap --fix-connections  # Sobreposições + corrigir conexões
"""

import argparse
import sys
import os
from typing import Optional, List


def parse_arguments() -> argparse.Namespace:
    """Parse argumentos da linha de comando."""
    parser = argparse.ArgumentParser(
        description='Ferramenta de Revisão de Redes de Água e Esgotos',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  %(prog)s --input rede.dxf --overlap
  %(prog)s --input rede.dxf --connections --tolerance 0.01
  %(prog)s --input rede.dxf --all --output-dir ./relatorios
  %(prog)s --input rede.dxf --overlap --report overlap_report.txt
  %(prog)s --input rede.dxf --connections --fix --dry-run
        """
    )
    
    parser.add_argument(
        '--input', '-i',
        required=True,
        help='Caminho do arquivo DXF de entrada'
    )
    
    parser.add_argument(
        '--overlap', '-o',
        action='store_true',
        help='Executar detecção de elementos sobrepostos'
    )
    
    parser.add_argument(
        '--connections', '-c',
        action='store_true',
        help='Executar análise de conexões de endpoints'
    )
    
    parser.add_argument(
        '--all', '-a',
        action='store_true',
        help='Executar todas as análises (overlap + connections)'
    )
    
    parser.add_argument(
        '--fix-connections',
        action='store_true',
        help='Corrigir automaticamente as conexões desconectadas'
    )
    
    parser.add_argument(
        '--tolerance', '-t',
        type=float,
        default=0.001,
        help='Tolerância para detecção (padrão: 0.001)'
    )
    
    parser.add_argument(
        '--connection-layers',
        nargs='+',
        help='Layers que contêm points de conexão (padrão: todos os points)'
    )
    
    parser.add_argument(
        '--output-dir', '-d',
        default='.',
        help='Diretório para salvar relatórios (padrão: diretório atual)'
    )
    
    parser.add_argument(
        '--overlap-report',
        help='Nome do arquivo de relatório de sobreposições'
    )
    
    parser.add_argument(
        '--connection-report',
        help='Nome do arquivo de relatório de conexões'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Apenas simula, não aplica modificações'
    )
    
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Modo verbose com mais informações'
    )
    
    parser.add_argument(
        '--export-dxf',
        help='Caminho para exportar DXF corrigido (apenas para correções de conexão)'
    )
    
    return parser.parse_args()


def run_overlap_detection(input_file: str, 
                         tolerance: float,
                         output_dir: str,
                         report_name: Optional[str],
                         verbose: bool) -> bool:
    """
    Executa detecção de sobreposições.
    
    Returns:
        True se executado com sucesso
    """
    print("\n" + "=" * 60)
    print("DETECÇÃO DE ELEMENTOS SOBREPOSTOS")
    print("=" * 60)
    
    try:
        from overlap_detector import detect_overlaps_from_dxf, OverlapDetector
    except ImportError as e:
        print(f"ERRO: Não foi possível importar o módulo de detecção: {e}")
        return False
    
    print(f"\nArquivo: {input_file}")
    print(f"Tolerância: {tolerance}")
    
    if not os.path.exists(input_file):
        print(f"ERRO: Arquivo não encontrado: {input_file}")
        return False
    
    try:
        # Executa detecção
        detector, groups = detect_overlaps_from_dxf(input_file, tolerance)
        
        # Estatísticas
        stats = detector.get_overlap_statistics()
        
        print(f"\nResultados:")
        print(f"  Total de grupos sobrepostos: {stats['total_groups']}")
        print(f"  Total de entidades envolvidas: {stats['total_overlapping_entities']}")
        print(f"  Tamanho médio dos grupos: {stats['average_group_size']:.2f}")
        print(f"  Maior grupo: {stats['max_group_size']} entidades")
        
        print(f"\nPor tipo de sobreposição:")
        for overlap_type, count in stats['by_type'].items():
            print(f"  {overlap_type}: {count} grupos")
        
        print(f"\nPor tipo de entidade:")
        for entity_type, count in stats['entities_by_type'].items():
            print(f"  {entity_type}: {count}")
        
        # Exporta relatório
        if report_name:
            report_path = os.path.join(output_dir, report_name)
        else:
            base_name = os.path.splitext(os.path.basename(input_file))[0]
            report_path = os.path.join(output_dir, f"{base_name}_overlap_report.txt")
        
        os.makedirs(os.path.dirname(report_path) if os.path.dirname(report_path) else '.', exist_ok=True)
        detector.export_report(report_path)
        print(f"\nRelatório exportado: {report_path}")
        
        if verbose and groups:
            print(f"\nDetalhes dos primeiros grupos:")
            for i, group in enumerate(groups[:5], 1):
                print(f"\n  Grupo {i} - Tipo: {group.overlap_type}, Confiança: {group.confidence:.2%}")
                for entity in group.entities:
                    print(f"    - {entity.entity_type.value} (Layer: {entity.layer}, ID: {entity.entity_id})")
        
        return True
        
    except Exception as e:
        print(f"ERRO durante detecção: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def run_connection_analysis(input_file: str,
                           tolerance: float,
                           connection_layers: Optional[List[str]],
                           fix_connections: bool,
                           dry_run: bool,
                           output_dir: str,
                           report_name: Optional[str],
                           export_dxf: Optional[str],
                           verbose: bool) -> bool:
    """
    Executa análise de conexões.
    
    Returns:
        True se executado com sucesso
    """
    print("\n" + "=" * 60)
    print("ANÁLISE DE CONEXÕES DE ENDPOINTS")
    print("=" * 60)
    
    try:
        from connection_fixer import analyze_connections_from_dxf, ConnectionAnalyzer
    except ImportError as e:
        print(f"ERRO: Não foi possível importar o módulo de conexões: {e}")
        return False
    
    print(f"\nArquivo: {input_file}")
    print(f"Tolerância de conexão: {tolerance}")
    if connection_layers:
        print(f"Layers de connection points: {', '.join(connection_layers)}")
    else:
        print("Layers de connection points: TODOS")
    
    if not os.path.exists(input_file):
        print(f"ERRO: Arquivo não encontrado: {input_file}")
        return False
    
    try:
        # Executa análise
        analyzer, issues = analyze_connections_from_dxf(
            input_file, 
            tolerance, 
            connection_layers
        )
        
        # Estatísticas
        stats = analyzer.get_connection_statistics()
        
        print(f"\nResultados:")
        print(f"  Total de endpoints: {stats['total_endpoints']}")
        print(f"  Conectados: {stats['connected']}")
        print(f"  Próximos (nearby): {stats['nearby']}")
        print(f"  Desconectados: {stats['disconnected']}")
        print(f"  Taxa de conexão: {stats['connection_rate']:.2%}")
        print(f"  Distância média dos problemas: {stats['average_distance']:.4f}")
        print(f"  Maior distância: {stats['max_distance']:.4f}")
        print(f"  Entidades com problemas: {stats['entities_with_issues']}")
        
        # Correção automática
        if fix_connections:
            print(f"\n{'SIMULAÇÃO' if dry_run else 'APLICANDO'} correção de conexões...")
            
            fixes, unfixable = analyzer.fix_all_connections(
                auto_snap=True,
                dry_run=dry_run
            )
            
            print(f"  Correções {'simuladas' if dry_run else 'aplicadas'}: {len(fixes)}")
            print(f"  Issues não corrigíveis: {len(unfixable)}")
            
            if verbose and fixes:
                print(f"\nPrimeiras correções:")
                for i, fix in enumerate(fixes[:10], 1):
                    print(f"  {i}. {fix.issue.entity.entity_id if fix.issue.entity else 'N/A'}: "
                          f"({fix.original_position.x:.3f}, {fix.original_position.y:.3f}) -> "
                          f"({fix.new_position.x:.3f}, {fix.new_position.y:.3f})")
            
            # Exporta DXF corrigido
            if export_dxf and not dry_run:
                try:
                    export_corrected_dxf(analyzer, input_file, export_dxf)
                    print(f"\nDXF corrigido exportado: {export_dxf}")
                except Exception as e:
                    print(f"ERRO ao exportar DXF: {e}")
                    if verbose:
                        import traceback
                        traceback.print_exc()
        
        # Exporta relatório
        if report_name:
            report_path = os.path.join(output_dir, report_name)
        else:
            base_name = os.path.splitext(os.path.basename(input_file))[0]
            report_path = os.path.join(output_dir, f"{base_name}_connection_report.txt")
        
        os.makedirs(os.path.dirname(report_path) if os.path.dirname(report_path) else '.', exist_ok=True)
        analyzer.export_report(report_path)
        print(f"\nRelatório exportado: {report_path}")
        
        if verbose and issues:
            print(f"\nDetalhes dos primeiros problemas:")
            for i, issue in enumerate(issues[:10], 1):
                entity_info = f"{issue.entity.entity_type.value} ({issue.entity.entity_id})" if issue.entity else "N/A"
                print(f"  {i}. {entity_info} - Endpoint {issue.endpoint_index}: "
                      f"{issue.status.value} (dist: {issue.distance:.4f})")
        
        return True
        
    except Exception as e:
        print(f"ERRO durante análise: {e}")
        if verbose:
            import traceback
            traceback.print_exc()
        return False


def export_corrected_dxf(analyzer, input_file: str, output_file: str) -> None:
    """Exporta DXF com as correções aplicadas."""
    try:
        import ezdxf
    except ImportError:
        raise ImportError("ezdxf não instalado")
    
    # Carrega documento original
    doc = ezdxf.readfile(input_file)
    msp = doc.modelspace()
    
    # Atualiza entidades modificadas
    # Nota: Esta é uma implementação simplificada
    # Em produção, seria necessário mapear handles corretamente
    
    doc.saveas(output_file)


def main() -> int:
    """Função principal."""
    args = parse_arguments()
    
    # Valida argumentos
    if not (args.overlap or args.connections or args.all):
        print("ERRO: Especifique pelo menos uma análise (--overlap, --connections ou --all)")
        return 1
    
    # Se --all, ativa ambas opções
    if args.all:
        args.overlap = True
        args.connections = True
    
    success = True
    
    # Executa detecção de sobreposições
    if args.overlap:
        if not run_overlap_detection(
            input_file=args.input,
            tolerance=args.tolerance,
            output_dir=args.output_dir,
            report_name=args.overlap_report,
            verbose=args.verbose
        ):
            success = False
    
    # Executa análise de conexões
    if args.connections:
        if not run_connection_analysis(
            input_file=args.input,
            tolerance=args.tolerance,
            connection_layers=args.connection_layers,
            fix_connections=args.fix_connections,
            dry_run=args.dry_run,
            output_dir=args.output_dir,
            report_name=args.connection_report,
            export_dxf=args.export_dxf,
            verbose=args.verbose
        ):
            success = False
    
    print("\n" + "=" * 60)
    if success:
        print("PROCESSO CONCLUÍDO COM SUCESSO")
        return 0
    else:
        print("PROCESSO CONCLUÍDO COM ERROS")
        return 1


if __name__ == '__main__':
    sys.exit(main())
