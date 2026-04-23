"""
Módulo de detecção de elementos sobrepostos em arquivos CAD.
Funcionalidade similar ao comando OVERKILL do AutoCAD, mas com validação manual.
"""

import math
from typing import List, Tuple, Dict, Set, Optional, Any
from dataclasses import dataclass
from collections import defaultdict

from cad_entities import (
    CadEntity, Line, Polyline, Point, Arc, Circle,
    EntityType, Point3D, bounding_boxes_overlap
)


@dataclass
class OverlapGroup:
    """Grupo de entidades que se sobrepõem."""
    entities: List[CadEntity]
    overlap_type: str  # 'exact', 'partial', 'different_layers'
    confidence: float  # 0.0 a 1.0
    
    def __str__(self) -> str:
        return f"OverlapGroup({len(self.entities)} entities, type={self.overlap_type})"


class OverlapDetector:
    """
    Detector de elementos sobrepostos em desenhos CAD.
    
    Características:
    - Detecta sobreposições entre diferentes tipos de entidades
    - Funciona independente de layer ou lineweight
    - Agrupa entidades sobrepostas para revisão manual
    - Fornece informações detalhadas para tomada de decisão
    """
    
    def __init__(self, tolerance: float = 0.001):
        """
        Inicializa o detector com uma tolerância.
        
        Args:
            tolerance: Tolerância para considerar sobreposição (unidades do desenho)
        """
        self.tolerance = tolerance
        self.entities: List[CadEntity] = []
        self.spatial_index: Dict[Tuple[int, int, int], List[CadEntity]] = defaultdict(list)
    
    def add_entity(self, entity: CadEntity) -> None:
        """Adiciona uma entidade ao detector."""
        self.entities.append(entity)
        
        # Indexa espacialmente usando bounding box
        bbox = entity.get_bounding_box()
        if bbox:
            min_pt, max_pt = bbox
            # Cria chave espacial baseada em coordenadas arredondadas
            key = self._get_spatial_key(min_pt, max_pt)
            self.spatial_index[key].append(entity)
    
    def add_entities(self, entities: List[CadEntity]) -> None:
        """Adiciona múltiplas entidades ao detector."""
        for entity in entities:
            self.add_entity(entity)
    
    def _get_spatial_key(self, min_pt: Point3D, max_pt: Point3D) -> Tuple[int, int, int]:
        """
        Gera uma chave espacial para indexamento.
        Divide o espaço em células para busca rápida.
        """
        cell_size = max(1.0, self.tolerance * 100)
        cx = int((min_pt.x + max_pt.x) / 2 / cell_size)
        cy = int((min_pt.y + max_pt.y) / 2 / cell_size)
        cz = int((min_pt.z + max_pt.z) / 2 / cell_size)
        return (cx, cy, cz)
    
    def _get_nearby_entities(self, entity: CadEntity) -> List[CadEntity]:
        """Retorna entidades próximas baseado no indexamento espacial."""
        bbox = entity.get_bounding_box()
        if not bbox:
            return []
        
        min_pt, max_pt = bbox
        base_key = self._get_spatial_key(min_pt, max_pt)
        
        nearby = []
        # Verifica célula atual e células adjacentes
        for dx in [-1, 0, 1]:
            for dy in [-1, 0, 1]:
                for dz in [-1, 0, 1]:
                    key = (base_key[0] + dx, base_key[1] + dy, base_key[2] + dz)
                    if key in self.spatial_index:
                        nearby.extend(self.spatial_index[key])
        
        # Remove a própria entidade
        return [e for e in nearby if e.entity_id != entity.entity_id]
    
    def find_overlaps(self) -> List[OverlapGroup]:
        """
        Encontra todos os grupos de entidades sobrepostas.
        
        Returns:
            Lista de OverlapGroup contendo entidades sobrepostas
        """
        groups: List[OverlapGroup] = []
        processed: Set[str] = set()
        
        for entity in self.entities:
            if entity.entity_id in processed:
                continue
            
            # Encontra entidades que se sobrepõem com esta
            overlapping = self._find_overlapping_entities(entity)
            
            if overlapping:
                # Determina o tipo de sobreposição
                overlap_type = self._classify_overlap(entity, overlapping)
                confidence = self._calculate_confidence(entity, overlapping)
                
                group_entities = [entity] + overlapping
                group = OverlapGroup(
                    entities=group_entities,
                    overlap_type=overlap_type,
                    confidence=confidence
                )
                groups.append(group)
                
                # Marca todas como processadas
                for e in group_entities:
                    processed.add(e.entity_id)
        
        return groups
    
    def _find_overlapping_entities(self, entity: CadEntity) -> List[CadEntity]:
        """Encontra entidades que se sobrepõem com a entidade dada."""
        overlapping = []
        nearby = self._get_nearby_entities(entity)
        
        for other in nearby:
            if other.entity_id == entity.entity_id:
                continue
            
            # Primeiro verifica bounding box para filtragem rápida
            bbox1 = entity.get_bounding_box()
            bbox2 = other.get_bounding_box()
            
            if bbox1 and bbox2 and not bounding_boxes_overlap(bbox1, bbox2, self.tolerance):
                continue
            
            # Verifica sobreposição específica por tipo
            if entity.overlaps_with(other, self.tolerance):
                overlapping.append(other)
        
        return overlapping
    
    def _classify_overlap(self, primary: CadEntity, others: List[CadEntity]) -> str:
        """Classifica o tipo de sobreposição."""
        # Verifica se todas estão no mesmo layer
        same_layer = all(e.layer == primary.layer for e in others)
        
        # Verifica se são exatamente iguais
        exact_match = True
        for other in others:
            if other.entity_type != primary.entity_type:
                exact_match = False
                break
            if other.layer != primary.layer:
                exact_match = False
                break
        
        if exact_match and same_layer:
            return 'exact'
        elif same_layer:
            return 'partial'
        else:
            return 'different_layers'
    
    def _calculate_confidence(self, primary: CadEntity, others: List[CadEntity]) -> float:
        """
        Calcula confiança na detecção de sobreposição.
        Baseado em quão similares são as entidades.
        """
        if not others:
            return 0.0
        
        confidence_sum = 0.0
        
        for other in others:
            score = 0.0
            
            # Mesmo tipo de entidade
            if other.entity_type == primary.entity_type:
                score += 0.4
            
            # Mesmo layer
            if other.layer == primary.layer:
                score += 0.3
            
            # Mesmas propriedades geométricas básicas
            if isinstance(primary, Line) and isinstance(other, Line):
                len1 = primary.length()
                len2 = other.length()
                if len1 > 0 and abs(len1 - len2) / len1 < self.tolerance:
                    score += 0.3
            elif isinstance(primary, Polyline) and isinstance(other, Polyline):
                len1 = primary.length()
                len2 = other.length()
                if len1 > 0 and abs(len1 - len2) / len1 < self.tolerance:
                    score += 0.3
            
            confidence_sum += score
        
        return confidence_sum / len(others)
    
    def get_overlap_statistics(self) -> Dict[str, Any]:
        """Retorna estatísticas sobre as sobreposições detectadas."""
        groups = self.find_overlaps()
        
        stats = {
            'total_groups': len(groups),
            'total_overlapping_entities': sum(len(g.entities) for g in groups),
            'by_type': {
                'exact': 0,
                'partial': 0,
                'different_layers': 0
            },
            'entities_by_type': defaultdict(int),
            'average_group_size': 0.0,
            'max_group_size': 0
        }
        
        for group in groups:
            stats['by_type'][group.overlap_type] = stats['by_type'].get(group.overlap_type, 0) + 1
            stats['max_group_size'] = max(stats['max_group_size'], len(group.entities))
            
            for entity in group.entities:
                stats['entities_by_type'][entity.entity_type.value] += 1
        
        if groups:
            stats['average_group_size'] = sum(len(g.entities) for g in groups) / len(groups)
        
        # Converte defaultdict para dict normal
        stats['entities_by_type'] = dict(stats['entities_by_type'])
        
        return stats
    
    def export_report(self, output_file: str) -> None:
        """
        Exporta um relatório detalhado das sobreposições.
        
        Args:
            output_file: Caminho do arquivo de saída
        """
        groups = self.find_overlaps()
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write("RELATÓRIO DE SOBREPOSIÇÕES\n")
            f.write("=" * 60 + "\n\n")
            
            stats = self.get_overlap_statistics()
            f.write("ESTATÍSTICAS:\n")
            f.write(f"  Total de grupos: {stats['total_groups']}\n")
            f.write(f"  Total de entidades envolvidas: {stats['total_overlapping_entities']}\n")
            f.write(f"  Tamanho médio dos grupos: {stats['average_group_size']:.2f}\n")
            f.write(f"  Maior grupo: {stats['max_group_size']} entidades\n\n")
            
            f.write("POR TIPO DE SOBREPOSIÇÃO:\n")
            for overlap_type, count in stats['by_type'].items():
                f.write(f"  {overlap_type}: {count} grupos\n")
            f.write("\n")
            
            f.write("POR TIPO DE ENTIDADE:\n")
            for entity_type, count in stats['entities_by_type'].items():
                f.write(f"  {entity_type}: {count}\n")
            f.write("\n")
            
            f.write("=" * 60 + "\n")
            f.write("DETALHAMENTO DOS GRUPOS\n")
            f.write("=" * 60 + "\n\n")
            
            for i, group in enumerate(groups, 1):
                f.write(f"GRUPO {i} - Tipo: {group.overlap_type}, Confiança: {group.confidence:.2%}\n")
                f.write("-" * 40 + "\n")
                
                for entity in group.entities:
                    f.write(f"  ID: {entity.entity_id}\n")
                    f.write(f"    Tipo: {entity.entity_type.value}\n")
                    f.write(f"    Layer: {entity.layer}\n")
                    f.write(f"    Handle: {entity.handle}\n")
                    
                    if isinstance(entity, Line):
                        f.write(f"    Start: ({entity.start_point.x:.3f}, {entity.start_point.y:.3f}, {entity.start_point.z:.3f})\n")
                        f.write(f"    End: ({entity.end_point.x:.3f}, {entity.end_point.y:.3f}, {entity.end_point.z:.3f})\n")
                        f.write(f"    Length: {entity.length():.3f}\n")
                    elif isinstance(entity, Polyline):
                        f.write(f"    Vertices: {len(entity.vertices)}\n")
                        f.write(f"    Closed: {entity.is_closed}\n")
                        f.write(f"    Length: {entity.length():.3f}\n")
                    elif isinstance(entity, Point):
                        f.write(f"    Position: ({entity.position.x:.3f}, {entity.position.y:.3f}, {entity.position.z:.3f})\n")
                    elif isinstance(entity, Circle):
                        f.write(f"    Center: ({entity.center.x:.3f}, {entity.center.y:.3f}, {entity.center.z:.3f})\n")
                        f.write(f"    Radius: {entity.radius:.3f}\n")
                    elif isinstance(entity, Arc):
                        f.write(f"    Center: ({entity.center.x:.3f}, {entity.center.y:.3f}, {entity.center.z:.3f})\n")
                        f.write(f"    Radius: {entity.radius:.3f}\n")
                    
                    f.write("\n")
                
                f.write("\n")


def detect_overlaps_from_dxf(dxf_path: str, tolerance: float = 0.001) -> Tuple[OverlapDetector, List[OverlapGroup]]:
    """
    Detecta sobreposições diretamente de um arquivo DXF.
    
    Args:
        dxf_path: Caminho do arquivo DXF
        tolerance: Tolerância para detecção
        
    Returns:
        Tupla com (detector, lista de grupos de sobreposição)
    """
    try:
        import ezdxf
    except ImportError:
        raise ImportError("ezdxf não instalado. Execute: pip install ezdxf")
    
    doc = ezdxf.readfile(dxf_path)
    msp = doc.modelspace()
    
    detector = OverlapDetector(tolerance=tolerance)
    
    # Processa LINE
    for line in msp.query('LINE'):
        cad_line = Line(
            entity_id=line.dxf.handle or f"LINE_{line.handle}",
            entity_type=EntityType.LINE,
            layer=line.dxf.layer,
            handle=line.dxf.handle or "",
            properties={'lineweight': line.dxf.lineweight},
            start_point=Point3D(*line.dxf.start.xyz),
            end_point=Point3D(*line.dxf.end.xyz)
        )
        detector.add_entity(cad_line)
    
    # Processa LWPOLYLINE
    for pline in msp.query('LWPOLYLINE'):
        vertices = [Point3D(*vertex[:3]) for vertex in pline.get_points()]
        cad_polyline = Polyline(
            entity_id=pline.dxf.handle or f"LWPOLYLINE_{pline.handle}",
            entity_type=EntityType.LWPOLYLINE,
            layer=pline.dxf.layer,
            handle=pline.dxf.handle or "",
            properties={
                'lineweight': pline.dxf.lineweight,
                'closed': pline.closed
            },
            vertices=vertices,
            is_closed=pline.closed
        )
        detector.add_entity(cad_polyline)
    
    # Processa POLYLINE
    for pline in msp.query('POLYLINE'):
        vertices = []
        for vertex in pline.vertices:
            vertices.append(Point3D(*vertex.dxf.location.xyz))
        
        cad_polyline = Polyline(
            entity_id=pline.dxf.handle or f"POLYLINE_{pline.handle}",
            entity_type=EntityType.POLYLINE,
            layer=pline.dxf.layer,
            handle=pline.dxf.handle or "",
            properties={'lineweight': pline.dxf.lineweight},
            vertices=vertices,
            is_closed=pline.is_closed
        )
        detector.add_entity(cad_polyline)
    
    # Processa POINT
    for point in msp.query('POINT'):
        cad_point = Point(
            entity_id=point.dxf.handle or f"POINT_{point.handle}",
            entity_type=EntityType.POINT,
            layer=point.dxf.layer,
            handle=point.dxf.handle or "",
            properties={},
            position=Point3D(*point.dxf.location.xyz)
        )
        detector.add_entity(cad_point)
    
    # Processa CIRCLE
    for circle in msp.query('CIRCLE'):
        cad_circle = Circle(
            entity_id=circle.dxf.handle or f"CIRCLE_{circle.handle}",
            entity_type=EntityType.CIRCLE,
            layer=circle.dxf.layer,
            handle=circle.dxf.handle or "",
            properties={'lineweight': circle.dxf.lineweight},
            center=Point3D(*circle.dxf.center.xyz),
            radius=circle.dxf.radius
        )
        detector.add_entity(cad_circle)
    
    # Processa ARC
    for arc in msp.query('ARC'):
        cad_arc = Arc(
            entity_id=arc.dxf.handle or f"ARC_{arc.handle}",
            entity_type=EntityType.ARC,
            layer=arc.dxf.layer,
            handle=arc.dxf.handle or "",
            properties={'lineweight': arc.dxf.lineweight},
            center=Point3D(*arc.dxf.center.xyz),
            radius=arc.dxf.radius,
            start_angle=math.radians(arc.dxf.start_angle),
            end_angle=math.radians(arc.dxf.end_angle)
        )
        detector.add_entity(cad_arc)
    
    groups = detector.find_overlaps()
    return detector, groups
