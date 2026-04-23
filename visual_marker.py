"""
Módulo de marcação visual para problemas em redes CAD.
Cria marcações visuais (círculos, revision clouds) em layers apropriados
para facilitar a identificação de problemas no desenho.
"""

import math
from typing import List, Tuple, Dict, Optional, Any
from dataclasses import dataclass

from cad_entities import CadEntity, Point3D
from overlap_detector import OverlapGroup
from connection_fixer import ConnectionIssue


@dataclass
class VisualMark:
    """Representa uma marcação visual."""
    position: Point3D
    mark_type: str  # 'circle', 'cloud', 'cross'
    size: float
    color: int  # ACI color (1-255)
    layer: str
    description: str
    related_entities: List[str]  # Entity IDs relacionados


class VisualMarker:
    """
    Criador de marcações visuais para problemas em desenhos CAD.
    
    Funcionalidades:
    - Cria circles ao redor de problemas
    - Cria crosses para marcar pontos específicos
    - Organiza em layers separados por tipo de problema
    - Mantém compatibilidade com DXF
    """
    
    def __init__(self, 
                 overlap_layer: str = "AUDIT_OVERLAPS",
                 connection_layer: str = "AUDIT_CONNECTIONS",
                 default_circle_radius: float = 1.0,
                 default_color: int = 1):  # Vermelho por padrão
        """
        Inicializa o marcador visual.
        
        Args:
            overlap_layer: Nome do layer para sobreposições
            connection_layer: Nome do layer para problemas de conexão
            default_circle_radius: Raio padrão dos círculos de marcação
            default_color: Cor ACI padrão (1=vermelho, 2=amarelo, 3=verde, etc.)
        """
        self.overlap_layer = overlap_layer
        self.connection_layer = connection_layer
        self.default_radius = default_circle_radius
        self.default_color = default_color
        self.marks: List[VisualMark] = []
    
    def add_overlap_mark(self, 
                        group: OverlapGroup,
                        radius: Optional[float] = None,
                        color: Optional[int] = None) -> VisualMark:
        """
        Adiciona marcação para um grupo de sobreposição.
        
        Args:
            group: OverlapGroup a marcar
            radius: Raio do círculo (opcional, usa padrão se None)
            color: Cor ACI (opcional, usa padrão se None)
            
        Returns:
            VisualMark criado
        """
        # Calcula posição central do grupo
        positions = []
        for entity in group.entities:
            bbox = entity.get_bounding_box()
            if bbox:
                min_pt, max_pt = bbox
                center = Point3D(
                    (min_pt.x + max_pt.x) / 2,
                    (min_pt.y + max_pt.y) / 2,
                    (min_pt.z + max_pt.z) / 2
                )
                positions.append(center)
        
        if not positions:
            return None
        
        # Posição média
        avg_x = sum(p.x for p in positions) / len(positions)
        avg_y = sum(p.y for p in positions) / len(positions)
        avg_z = sum(p.z for p in positions) / len(positions)
        center = Point3D(avg_x, avg_y, avg_z)
        
        # Determina tamanho baseado na extensão do grupo
        if radius is None:
            max_dist = 0
            for pos in positions:
                dist = math.sqrt((pos.x - avg_x)**2 + (pos.y - avg_y)**2)
                max_dist = max(max_dist, dist)
            radius = max(max_dist * 1.5, self.default_radius)
        
        # Cor baseada no tipo de sobreposição
        if color is None:
            if group.overlap_type == 'exact':
                color = 1  # Vermelho
            elif group.overlap_type == 'partial':
                color = 2  # Amarelo
            else:  # different_layers
                color = 30  # Azul claro
        
        entity_ids = [e.entity_id for e in group.entities]
        description = f"OVERLAP: {group.overlap_type} ({len(group.entities)} entities)"
        
        mark = VisualMark(
            position=center,
            mark_type='circle',
            size=radius,
            color=color,
            layer=self.overlap_layer,
            description=description,
            related_entities=entity_ids
        )
        
        self.marks.append(mark)
        return mark
    
    def add_connection_mark(self,
                           issue: ConnectionIssue,
                           radius: Optional[float] = None,
                           color: Optional[int] = None) -> VisualMark:
        """
        Adiciona marcação para um problema de conexão.
        
        Args:
            issue: ConnectionIssue a marcar
            radius: Raio do círculo (opcional)
            color: Cor ACI (opcional)
            
        Returns:
            VisualMark criado
        """
        position = issue.endpoint_position
        
        if radius is None:
            # Tamanho baseado na distância ao point mais próximo
            if issue.distance < float('inf'):
                radius = max(issue.distance * 2, self.default_radius * 0.5)
            else:
                radius = self.default_radius
        
        # Cor baseada no status
        if color is None:
            from connection_fixer import ConnectionStatus
            if issue.status == ConnectionStatus.NEARBY:
                color = 2  # Amarelo
            else:  # DISCONNECTED
                color = 1  # Vermelho
        
        entity_id = issue.entity.entity_id if issue.entity else "UNKNOWN"
        description = f"CONNECTION: {issue.status.value} (dist={issue.distance:.4f})"
        
        mark = VisualMark(
            position=position,
            mark_type='circle',
            size=radius,
            color=color,
            layer=self.connection_layer,
            description=description,
            related_entities=[entity_id]
        )
        
        self.marks.append(mark)
        return mark
    
    def add_marks_for_overlaps(self, 
                               groups: List[OverlapGroup],
                               radius: Optional[float] = None,
                               color: Optional[int] = None) -> int:
        """
        Adiciona marcações para múltiplos grupos de sobreposição.
        
        Args:
            groups: Lista de OverlapGroup
            radius: Raio padrão para todos
            color: Cor padrão para todos
            
        Returns:
            Número de marcações criadas
        """
        count = 0
        for group in groups:
            mark = self.add_overlap_mark(group, radius, color)
            if mark:
                count += 1
        return count
    
    def add_marks_for_connections(self,
                                  issues: List[ConnectionIssue],
                                  radius: Optional[float] = None,
                                  color: Optional[int] = None) -> int:
        """
        Adiciona marcações para múltiplos problemas de conexão.
        
        Args:
            issues: Lista de ConnectionIssue
            radius: Raio padrão para todos
            color: Cor padrão para todos
            
        Returns:
            Número de marcações criadas
        """
        count = 0
        for issue in issues:
            mark = self.add_connection_mark(issue, radius, color)
            if mark:
                count += 1
        return count
    
    def export_to_dxf(self, 
                     input_dxf_path: str,
                     output_dxf_path: str,
                     create_clouds: bool = False) -> None:
        """
        Exporta marcações para um arquivo DXF.
        
        Args:
            input_dxf_path: Caminho do DXF original
            output_dxf_path: Caminho do DXF com marcações
            create_clouds: Se True, cria revision clouds em vez de círculos
        """
        try:
            import ezdxf
        except ImportError:
            raise ImportError("ezdxf não instalado. Execute: pip install ezdxf")
        
        # Carrega o DXF original
        doc = ezdxf.readfile(input_dxf_path)
        msp = doc.modelspace()
        
        # Cria layers se não existirem
        for layer_name in [self.overlap_layer, self.connection_layer]:
            if layer_name not in doc.layers:
                doc.layers.new(name=layer_name, dxfattribs={'color': 7})
        
        # Adiciona marcações
        for mark in self.marks:
            # Garante que o layer da marcação existe
            if mark.layer not in doc.layers:
                doc.layers.new(name=mark.layer, dxfattribs={'color': 7})
            
            if mark.mark_type == 'circle':
                self._create_circle(msp, mark, create_clouds)
            elif mark.mark_type == 'cross':
                self._create_cross(msp, mark)
        
        # Salva o novo DXF
        doc.saveas(output_dxf_path)
        print(f"DXF com marcações salvo em: {output_dxf_path}")
        print(f"Total de marcações: {len(self.marks)}")
    
    def _create_circle(self, msp, mark: VisualMark, as_cloud: bool = False) -> None:
        """Cria um círculo ou cloud no modelspace."""
        if as_cloud:
            # Cria uma nuvem de revisão simplificada (círculo com vértices)
            self._create_cloud(msp, mark)
        else:
            # Círculo simples
            msp.add_circle(
                center=(mark.position.x, mark.position.y, mark.position.z),
                radius=mark.size,
                dxfattribs={
                    'layer': mark.layer,
                    'color': mark.color
                }
            )
            
            # Adiciona texto descritivo (opcional, pode ser removido se poluir muito)
            # msp.add_text(
            #     mark.description,
            #     dxfattribs={
            #         'layer': mark.layer,
            #         'color': mark.color,
            #         'height': mark.size * 0.3
            #     }
            # ).set_pos((mark.position.x, mark.position.y), align='CENTER')
    
    def _create_cloud(self, msp, mark: VisualMark) -> None:
        """Cria uma nuvem de revisão simplificada usando polyline."""
        num_segments = 24  # Número de segmentos para a nuvem
        points = []
        
        # Raio externo e interno para criar o efeito de nuvem
        outer_radius = mark.size
        inner_radius = mark.size * 0.85
        
        for i in range(num_segments):
            angle = (i / num_segments) * 2 * math.pi
            # Alterna entre raio interno e externo para criar lobos
            if i % 2 == 0:
                r = outer_radius
            else:
                r = inner_radius
            
            x = mark.position.x + r * math.cos(angle)
            y = mark.position.y + r * math.sin(angle)
            z = mark.position.z
            points.append((x, y, z))
        
        # Fecha a nuvem
        if points:
            points.append(points[0])
        
        # Cria polyline fechada
        pline = msp.add_lwpolyline(
            points,
            dxfattribs={
                'layer': mark.layer,
                'color': mark.color,
                'closed': True,
                'lineweight': 25  # Um pouco mais grossa
            }
        )
    
    def _create_cross(self, msp, mark: VisualMark) -> None:
        """Cria uma marcação em X."""
        size = mark.size
        center = mark.position
        
        # Linha 1
        msp.add_line(
            start=(center.x - size, center.y - size, center.z),
            end=(center.x + size, center.y + size, center.z),
            dxfattribs={
                'layer': mark.layer,
                'color': mark.color
            }
        )
        
        # Linha 2
        msp.add_line(
            start=(center.x - size, center.y + size, center.z),
            end=(center.x + size, center.y - size, center.z),
            dxfattribs={
                'layer': mark.layer,
                'color': mark.color
            }
        )
    
    def clear_marks(self) -> None:
        """Limpa todas as marcações."""
        self.marks = []
    
    def get_statistics(self) -> Dict[str, Any]:
        """Retorna estatísticas sobre as marcações."""
        stats = {
            'total_marks': len(self.marks),
            'by_type': {},
            'by_layer': {}
        }
        
        for mark in self.marks:
            # Por tipo
            if mark.mark_type not in stats['by_type']:
                stats['by_type'][mark.mark_type] = 0
            stats['by_type'][mark.mark_type] += 1
            
            # Por layer
            if mark.layer not in stats['by_layer']:
                stats['by_layer'][mark.layer] = 0
            stats['by_layer'][mark.layer] += 1
        
        return stats


def mark_problems_in_dxf(input_dxf_path: str,
                        output_dxf_path: str,
                        overlap_groups: List[OverlapGroup] = None,
                        connection_issues: List[ConnectionIssue] = None,
                        overlap_radius: float = None,
                        connection_radius: float = None,
                        create_clouds: bool = False) -> int:
    """
    Função utilitária para marcar problemas em um DXF.
    
    Args:
        input_dxf_path: DXF original
        output_dxf_path: DXF com marcações
        overlap_groups: Grupos de sobreposição a marcar
        connection_issues: Problemas de conexão a marcar
        overlap_radius: Raio para marcações de sobreposição
        connection_radius: Raio para marcações de conexão
        create_clouds: Se True, usa clouds em vez de círculos
        
    Returns:
        Número total de marcações criadas
    """
    marker = VisualMarker()
    
    total_marks = 0
    
    if overlap_groups:
        count = marker.add_marks_for_overlaps(
            overlap_groups, 
            radius=overlap_radius
        )
        total_marks += count
        print(f"Marcadas {count} sobreposições")
    
    if connection_issues:
        count = marker.add_marks_for_connections(
            connection_issues,
            radius=connection_radius
        )
        total_marks += count
        print(f"Marcados {count} problemas de conexão")
    
    if total_marks > 0:
        marker.export_to_dxf(
            input_dxf_path,
            output_dxf_path,
            create_clouds=create_clouds
        )
    else:
        print("Nenhum problema para marcar.")
    
    return total_marks
