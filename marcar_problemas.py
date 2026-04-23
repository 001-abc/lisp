#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script para marcar problemas em um arquivo DXF existente.
Uso: python marcar_problemas.py <arquivo_dxf> [opções]

Exemplos:
  python marcar_problemas.py rede.dxf
  python marcar_problemas.py rede.dxf --clouds --tolerance 0.05 --radius 5
  python marcar_problemas.py rede.dxf --connection-layers CONEXOES PONTOS
"""

import os
import sys
import argparse

# Adiciona o diretório do script ao PATH
script_dir = os.path.dirname(os.path.abspath(__file__))
if script_dir not in sys.path:
    sys.path.insert(0, script_dir)


def main():
    parser = argparse.ArgumentParser(
        description='Marca problemas de sobreposição e conexão em arquivos DXF de redes de água/esgoto.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemplos de uso:
  python marcar_problemas.py rede.dxf
      - Marca problemas com configurações padrão
      
  python marcar_problemas.py rede.dxf --clouds
      - Usa revision clouds em vez de círculos
      
  python marcar_problemas.py rede.dxf --tolerance 0.05 --overlap-radius 3 --connection-radius 1.5
      - Ajusta tolerância e tamanhos das marcações
      
  python marcar_problemas.py rede.dxf --connection-layers CONEXOES PONTOS
      - Especifica layers que contêm points de conexão
      
  python marcar_problemas.py rede.dxf --output rede_auditado.dxf
      - Define nome do arquivo de saída
        """
    )
    
    parser.add_argument('dxf_file', help='Caminho do arquivo DXF a ser analisado')
    
    parser.add_argument('--output', '-o', 
                        help='Caminho do arquivo DXF de saída (padrão: <original>_marked.dxf)')
    
    parser.add_argument('--tolerance', '-t', type=float, default=0.001,
                        help='Tolerância para detecção de sobreposições e conexões (padrão: 0.001)')
    
    parser.add_argument('--overlap-radius', '-r', type=float, default=None,
                        help='Raio das marcações de sobreposição (padrão: automático)')
    
    parser.add_argument('--connection-radius', '-c', type=float, default=None,
                        help='Raio das marcações de conexão (padrão: automático)')
    
    parser.add_argument('--connection-layers', '-l', nargs='+', default=None,
                        help='Layers que contêm points de conexão (padrão: busca em todos)')
    
    parser.add_argument('--clouds', action='store_true',
                        help='Usa revision clouds em vez de círculos para marcações')
    
    parser.add_argument('--no-overlaps', action='store_true',
                        help='Não marca sobreposições, apenas conexões')
    
    parser.add_argument('--no-connections', action='store_true',
                        help='Não marca conexões, apenas sobreposições')
    
    args = parser.parse_args()
    
    # Verifica se arquivo existe
    if not os.path.exists(args.dxf_file):
        print(f"ERRO: Arquivo não encontrado: {args.dxf_file}")
        sys.exit(1)
    
    print("=" * 60)
    print("FERRAMENTA DE MARCAÇÃO DE PROBLEMAS EM REDES CAD")
    print("=" * 60)
    print(f"\nArquivo de entrada: {args.dxf_file}")
    
    # Determina arquivo de saída
    if args.output:
        output_file = args.output
    else:
        base_name = os.path.splitext(args.dxf_file)[0]
        output_file = f"{base_name}_marked.dxf"
    
    print(f"Arquivo de saída: {output_file}")
    print(f"Tolerância: {args.tolerance}")
    print(f"Revision clouds: {'Sim' if args.clouds else 'Não'}")
    print()
    
    # Passo 1: Detectar sobreposições
    overlap_groups = []
    if not args.no_overlaps:
        print("-" * 60)
        print("ETAPA 1: Detectando sobreposições...")
        from overlap_detector import detect_overlaps_from_dxf
        
        detector, groups = detect_overlaps_from_dxf(
            args.dxf_file, 
            tolerance=args.tolerance
        )
        overlap_groups = groups
        
        stats = detector.get_overlap_statistics()
        print(f"  Grupos encontrados: {stats['total_groups']}")
        print(f"  Entidades envolvidas: {stats['total_overlapping_entities']}")
        
        if stats['by_type']:
            print("  Por tipo:")
            for overlap_type, count in stats['by_type'].items():
                print(f"    {overlap_type}: {count}")
    else:
        print("-" * 60)
        print("ETAPA 1: Pulando detecção de sobreposições (--no-overlaps)")
    
    # Passo 2: Analisar conexões
    connection_issues = []
    if not args.no_connections:
        print("\n" + "-" * 60)
        print("ETAPA 2: Analisando conexões...")
        from connection_fixer import analyze_connections_from_dxf
        
        analyzer, issues = analyze_connections_from_dxf(
            args.dxf_file,
            connection_tolerance=args.tolerance,
            connection_point_layers=args.connection_layers
        )
        connection_issues = issues
        
        stats = analyzer.get_connection_statistics()
        print(f"  Total de endpoints: {stats['total_endpoints']}")
        print(f"  Conectados: {stats['connected']}")
        print(f"  Desconectados: {stats['disconnected']}")
        print(f"  Próximos (nearby): {stats['nearby']}")
        print(f"  Taxa de conexão: {stats['connection_rate']:.2%}")
    else:
        print("\n" + "-" * 60)
        print("ETAPA 2: Pulando análise de conexões (--no-connections)")
    
    # Passo 3: Criar marcações visuais
    if not overlap_groups and not connection_issues:
        print("\n" + "=" * 60)
        print("NENHUM PROBLEMA ENCONTRADO!")
        print("O arquivo parece estar correto.")
        print("=" * 60)
        return
    
    print("\n" + "-" * 60)
    print("ETAPA 3: Criando marcações visuais...")
    from visual_marker import mark_problems_in_dxf
    
    overlap_radius = args.overlap_radius
    connection_radius = args.connection_radius
    
    total_marks = mark_problems_in_dxf(
        input_dxf_path=args.dxf_file,
        output_dxf_path=output_file,
        overlap_groups=overlap_groups if not args.no_overlaps else None,
        connection_issues=connection_issues if not args.no_connections else None,
        overlap_radius=overlap_radius,
        connection_radius=connection_radius,
        create_clouds=args.clouds
    )
    
    # Resumo final
    print("\n" + "=" * 60)
    print("RESUMO")
    print("=" * 60)
    print(f"Sobreposições detectadas: {len(overlap_groups)}")
    print(f"Problemas de conexão: {len(connection_issues)}")
    print(f"Total de marcações: {total_marks}")
    print(f"\nArquivo marcado salvo em: {output_file}")
    print("\nPRÓXIMOS PASSOS:")
    print("1. Abra o arquivo marcado no AutoCAD")
    print("2. Use o layer 'AUDIT_OVERLAPS' para ver sobreposições")
    print("3. Use o layer 'AUDIT_CONNECTIONS' para ver problemas de conexão")
    print("4. Desligue layers desnecessários para melhor visualização")
    print("5. Consulte os relatórios de texto para detalhes de cada problema")
    print("=" * 60)


if __name__ == '__main__':
    main()
