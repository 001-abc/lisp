"""
Módulo de correção de conexões de endpoints em redes CAD.
Analisa e corrige conexões entre linhas/polilinhas e points de conexão.
"""

import math
from typing import List, Tuple, Dict, Set, Optional, Any
from dataclasses import dataclass
from enum import Enum

from cad_entities import (
    CadEntity, Line, Polyline, Point as CadPoint,
    EntityType, Point3D
)


class ConnectionStatus(Enum):
    """Status da conexão de um endpoint."""
    CONNECTED = "connected"
    NEARBY = "nearby"  # Perto mas não conectado
    DISCONNECTED = "disconnected"  # Sem point próximo


@dataclass
class ConnectionIssue:
    """Representa um problema de conexão identificado."""
    entity: CadEntity
    endpoint_index: int  # 0 para início, -1 para fim (polylines podem ter mais)
    endpoint_position: Point3D
    status: ConnectionStatus
    nearest_point: Optional[CadPoint]
    distance: float
    suggested_correction: Optional[Point3D] = None
    
    def __str__(self) -> str:
        return f"ConnectionIssue({self.entity.entity_id}, endpoint={self.endpoint_index}, status={self.status.value})"


@dataclass
class ConnectionFix:
    """Representa uma correção aplicada ou sugerida."""
    issue: ConnectionIssue
    original_position: Point3D
    new_position: Point3D
    applied: bool = False
    
    def __str__(self) -> str:
        status = "applied" if self.applied else "suggested"
        return f"ConnectionFix({status}: {self.original_position} -> {self.new_position})"


class ConnectionAnalyzer:
    """
    Analisador e corretor de conexões de endpoints em redes CAD.
    
    Funcionalidades:
    - Identifica endpoints de lines e polylines
    - Busca points de conexão próximos
    - Detecta desconexões
    - Sugere ou aplica correções
    """
    
    def __init__(self, connection_tolerance: float = 0.001):
        """
        Inicializa o analisador com tolerância de conexão.
        
        Args:
            connection_tolerance: Distância máxima para considerar conectado
        """
        self.connection_tolerance = connection_tolerance
        self.entities: List[CadEntity] = []
        self.connection_points: List[CadPoint] = []
        self.spatial_index: Dict[Tuple[int, int], List[CadPoint]] = {}
    
    def add_entity(self, entity: CadEntity) -> None:
        """Adiciona uma entidade para análise."""
        self.entities.append(entity)
    
    def add_entities(self, entities: List[CadEntity]) -> None:
        """Adiciona múltiplas entidades para análise."""
        self.entities.extend(entities)
    
    def add_connection_point(self, point: CadPoint) -> None:
        """
        Adiciona um point de conexão.
        
        Args:
            point: Point que representa uma conexão na rede
        """
        self.connection_points.append(point)
        self._index_connection_point(point)
    
    def add_connection_points(self, points: List[CadPoint]) -> None:
        """Adiciona múltiplos points de conexão."""
        for point in points:
            self.add_connection_point(point)
    
    def _index_connection_point(self, point: CadPoint) -> None:
        """Indexa espacialmente um point de conexão."""
        cell_size = max(1.0, self.connection_tolerance * 100)
        cx = int(point.position.x / cell_size)
        cy = int(point.position.y / cell_size)
        key = (cx, cy)
        
        if key not in self.spatial_index:
            self.spatial_index[key] = []
        self.spatial_index[key].append(point)
    
    def _get_nearby_connection_points(self, position: Point3D) -> List[CadPoint]:
        """Retorna points de conexão próximos a uma posição."""
        cell_size = max(1.0, self.connection_tolerance * 100)
        cx = int(position.x / cell_size)
        cy = int(position.y / cell_size)
        
        nearby = []
        # Verifica célula atual e adjacentes
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                key = (cx + dx, cy + dy)
                if key in self.spatial_index:
                    nearby.extend(self.spatial_index[key])
        
        return nearby
    
    def get_entity_endpoints(self, entity: CadEntity) -> List[Tuple[int, Point3D]]:
        """
        Retorna os endpoints de uma entidade.
        
        Returns:
            Lista de tuplas (endpoint_index, position)
        """
        endpoints = []
        
        if isinstance(entity, Line):
            endpoints.append((0, entity.start_point))
            endpoints.append((1, entity.end_point))
        
        elif isinstance(entity, Polyline):
            if entity.vertices:
                endpoints.append((0, entity.vertices[0]))
                if not entity.is_closed and len(entity.vertices) > 1:
                    endpoints.append((-1, entity.vertices[-1]))
        
        return endpoints
    
    def analyze_endpoint(self, endpoint_pos: Point3D) -> ConnectionIssue:
        """
        Analisa a conexão de um endpoint específico.
        
        Args:
            endpoint_pos: Posição do endpoint a analisar
            
        Returns:
            ConnectionIssue descrevendo o status da conexão
        """
        nearby_points = self._get_nearby_connection_points(endpoint_pos)
        
        if not nearby_points:
            return ConnectionIssue(
                entity=None,
                endpoint_index=0,
                endpoint_position=endpoint_pos,
                status=ConnectionStatus.DISCONNECTED,
                nearest_point=None,
                distance=float('inf')
            )
        
        # Encontra o point mais próximo
        nearest = None
        min_distance = float('inf')
        
        for point in nearby_points:
            distance = endpoint_pos.distance_to(point.position)
            if distance < min_distance:
                min_distance = distance
                nearest = point
        
        if min_distance <= self.connection_tolerance:
            status = ConnectionStatus.CONNECTED
        elif min_distance <= self.connection_tolerance * 10:  # Tolerância estendida para "nearby"
            status = ConnectionStatus.NEARBY
        else:
            status = ConnectionStatus.DISCONNECTED
        
        return ConnectionIssue(
            entity=None,
            endpoint_index=0,
            endpoint_position=endpoint_pos,
            status=status,
            nearest_point=nearest,
            distance=min_distance,
            suggested_correction=nearest.position if nearest else None
        )
    
    def analyze_all_connections(self) -> List[ConnectionIssue]:
        """
        Analisa todas as conexões de todas as entidades.
        
        Returns:
            Lista de ConnectionIssue para endpoints problemáticos
        """
        issues = []
        
        for entity in self.entities:
            endpoints = self.get_entity_endpoints(entity)
            
            for idx, position in endpoints:
                issue = self.analyze_endpoint(position)
                issue.entity = entity
                issue.endpoint_index = idx
                
                # Apenas reporta problemas (não conectados ou nearby)
                if issue.status != ConnectionStatus.CONNECTED:
                    issues.append(issue)
        
        return issues
    
    def fix_connection(self, issue: ConnectionIssue, auto_snap: bool = True) -> Optional[ConnectionFix]:
        """
        Corrige uma conexão problemática.
        
        Args:
            issue: ConnectionIssue a corrigir
            auto_snap: Se True, conecta automaticamente ao point mais próximo
            
        Returns:
            ConnectionFix se a correção foi aplicada ou sugerida
        """
        if issue.status == ConnectionStatus.CONNECTED:
            return None
        
        if not issue.nearest_point and not auto_snap:
            return None
        
        # Determina a nova posição
        if issue.nearest_point:
            new_position = issue.nearest_point.position
        else:
            # Não há point próximo, não pode corrigir automaticamente
            return None
        
        fix = ConnectionFix(
            issue=issue,
            original_position=issue.endpoint_position,
            new_position=new_position,
            applied=True
        )
        
        # Aplica a correção na entidade
        self._apply_fix(fix)
        
        return fix
    
    def _apply_fix(self, fix: ConnectionFix) -> None:
        """Aplica fisicamente a correção na entidade."""
        entity = fix.issue.entity
        if not entity:
            return
        
        endpoint_idx = fix.issue.endpoint_index
        
        if isinstance(entity, Line):
            if endpoint_idx == 0:
                entity.start_point = fix.new_position
            elif endpoint_idx == 1:
                entity.end_point = fix.new_position
        
        elif isinstance(entity, Polyline):
            if entity.vertices:
                if endpoint_idx == 0:
                    entity.vertices[0] = fix.new_position
                elif endpoint_idx == -1:
                    entity.vertices[-1] = fix.new_position
    
    def fix_all_connections(self, auto_snap: bool = True, 
                           dry_run: bool = False) -> Tuple[List[ConnectionFix], List[ConnectionIssue]]:
        """
        Corrige todas as conexões problemáticas.
        
        Args:
            auto_snap: Se True, conecta automaticamente aos points mais próximos
            dry_run: Se True, apenas simula sem aplicar mudanças
            
        Returns:
            Tupla com (lista de correções aplicadas, lista de issues não corrigíveis)
        """
        fixes = []
        unfixable = []
        
        issues = self.analyze_all_connections()
        
        for issue in issues:
            if dry_run:
                # Apenas coleta informações
                fix = ConnectionFix(
                    issue=issue,
                    original_position=issue.endpoint_position,
                    new_position=issue.suggested_correction or issue.endpoint_position,
                    applied=False
                )
                fixes.append(fix)
            else:
                fix = self.fix_connection(issue, auto_snap)
                if fix:
                    fixes.append(fix)
                else:
                    unfixable.append(issue)
        
        return fixes, unfixable
    
    def get_connection_statistics(self) -> Dict[str, Any]:
        """Retorna estatísticas sobre as conexões."""
        issues = self.analyze_all_connections()
        
        stats = {
            'total_endpoints': 0,
            'connected': 0,
            'nearby': 0,
            'disconnected': 0,
            'connection_rate': 0.0,
            'average_distance': 0.0,
            'max_distance': 0.0,
            'entities_with_issues': set()
        }
        
        total_distance = 0.0
        distance_count = 0
        
        # Conta todos os endpoints
        for entity in self.entities:
            endpoints = self.get_entity_endpoints(entity)
            stats['total_endpoints'] += len(endpoints)
        
        # Processa issues
        for issue in issues:
            if issue.status == ConnectionStatus.NEARBY:
                stats['nearby'] += 1
            elif issue.status == ConnectionStatus.DISCONNECTED:
                stats['disconnected'] += 1
            
            if issue.distance < float('inf'):
                total_distance += issue.distance
                distance_count += 1
                stats['max_distance'] = max(stats['max_distance'], issue.distance)
            
            if issue.entity:
                stats['entities_with_issues'].add(issue.entity.entity_id)
        
        # Calcula endpoints conectados
        stats['connected'] = stats['total_endpoints'] - len(issues)
        
        # Taxa de conexão
        if stats['total_endpoints'] > 0:
            stats['connection_rate'] = stats['connected'] / stats['total_endpoints']
        
        # Distância média
        if distance_count > 0:
            stats['average_distance'] = total_distance / distance_count
        
        # Converte set para contagem
        stats['entities_with_issues'] = len(stats['entities_with_issues'])
        
        return stats
    
    def export_report(self, output_file: str) -> None:
        """
        Exporta relatório detalhado das conexões.
        
        Args:
            output_file: Caminho do arquivo de saída
        """
        issues = self.analyze_all_connections()
        stats = self.get_connection_statistics()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("RELATÓRIO DE CONEXÕES DE ENDPOINTS\n")
            f.write("=" * 60 + "\n\n")
            
            f.write("ESTATÍSTICAS:\n")
            f.write(f"  Total de endpoints: {stats['total_endpoints']}\n")
            f.write(f"  Conectados: {stats['connected']}\n")
            f.write(f"  Próximos (nearby): {stats['nearby']}\n")
            f.write(f"  Desconectados: {stats['disconnected']}\n")
            f.write(f"  Taxa de conexão: {stats['connection_rate']:.2%}\n")
            f.write(f"  Distância média dos problemas: {stats['average_distance']:.4f}\n")
            f.write(f"  Maior distância encontrada: {stats['max_distance']:.4f}\n")
            f.write(f"  Entidades com problemas: {stats['entities_with_issues']}\n\n")
            
            f.write("=" * 60 + "\n")
            f.write("PROBLEMAS DETECTADOS\n")
            f.write("=" * 60 + "\n\n")
            
            # Agrupa por status
            by_status = {}
            for issue in issues:
                status = issue.status.value
                if status not in by_status:
                    by_status[status] = []
                by_status[status].append(issue)
            
            for status, status_issues in sorted(by_status.items()):
                f.write(f"\n{status.upper()} ({len(status_issues)} ocorrências)\n")
                f.write("-" * 40 + "\n")
                
                for i, issue in enumerate(status_issues[:50], 1):  # Limita a 50 por status
                    f.write(f"{i}. Entity: {issue.entity.entity_id if issue.entity else 'N/A'}\n")
                    f.write(f"   Tipo: {issue.entity.entity_type.value if issue.entity else 'N/A'}\n")
                    f.write(f"   Endpoint: {issue.endpoint_index}\n")
                    f.write(f"   Posição: ({issue.endpoint_position.x:.3f}, {issue.endpoint_position.y:.3f}, {issue.endpoint_position.z:.3f})\n")
                    f.write(f"   Distância ao point mais próximo: {issue.distance:.4f}\n")
                    
                    if issue.nearest_point:
                        f.write(f"   Nearest Point: {issue.nearest_point.entity_id}\n")
                        f.write(f"   Point Position: ({issue.nearest_point.position.x:.3f}, {issue.nearest_point.position.y:.3f}, {issue.nearest_point.position.z:.3f})\n")
                    
                    if issue.suggested_correction:
                        f.write(f"   Correção Sugerida: ({issue.suggested_correction.x:.3f}, {issue.suggested_correction.y:.3f}, {issue.suggested_correction.z:.3f})\n")
                    
                    f.write("\n")
                
                if len(status_issues) > 50:
                    f.write(f"... e mais {len(status_issues) - 50} ocorrências\n")


def analyze_connections_from_dxf(dxf_path: str, 
                                 connection_tolerance: float = 0.001,
                                 connection_point_layers: Optional[List[str]] = None) -> Tuple[ConnectionAnalyzer, List[ConnectionIssue]]:
    """
    Analisa conexões diretamente de um arquivo DXF.
    
    Args:
        dxf_path: Caminho do arquivo DXF
        connection_tolerance: Tolerância para considerar conectado
        connection_point_layers: Lista de layers que contêm points de conexão
                                (se None, usa todos os points)
    
    Returns:
        Tupla com (analyzer, lista de issues)
    """
    try:
        import ezdxf
    except ImportError:
        raise ImportError("ezdxf não instalado. Execute: pip install ezdxf")
    
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    
    analyzer = ConnectionAnalyzer(connection_tolerance=connection_tolerance)
    
    # Carrega connection points
    point_query = 'POINT'
    for point in msp.query(point_query):
        # Filtra por layer se especificado
        if connection_point_layers and point.dxf.layer not in connection_point_layers:
            continue
        
        cad_point = CadPoint(
            entity_id=point.dxf.handle or f"POINT_{point.handle}",
            entity_type=EntityType.POINT,
            layer=point.dxf.layer,
            handle=point.dxf.handle or "",
            properties={},
            position=Point3D(*point.dxf.location.xyz)
        )
        analyzer.add_connection_point(cad_point)
    
    # Carrega linhas
    for line in msp.query('LINE'):
        cad_line = Line(
            entity_id=line.dxf.handle or f"LINE_{line.handle}",
            entity_type=EntityType.LINE,
            layer=line.dxf.layer,
            handle=line.dxf.handle or "",
            properties={},
            start_point=Point3D(*line.dxf.start.xyz),
            end_point=Point3D(*line.dxf.end.xyz)
        )
        analyzer.add_entity(cad_line)
    
    # Carrega polilinhas
    for pline in msp.query('LWPOLYLINE'):
        vertices = [Point3D(*vertex[:3]) for vertex in pline.get_points()]
        cad_polyline = Polyline(
            entity_id=pline.dxf.handle or f"LWPOLYLINE_{pline.handle}",
            entity_type=EntityType.LWPOLYLINE,
            layer=pline.dxf.layer,
            handle=pline.dxf.handle or "",
            properties={},
            vertices=vertices,
            is_closed=pline.closed
        )
        analyzer.add_entity(cad_polyline)
    
    issues = analyzer.analyze_all_connections()
    return analyzer, issues
