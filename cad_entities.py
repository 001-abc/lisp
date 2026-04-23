"""
Módulo de utilitários para manipulação de entidades CAD.
Define classes e funções auxiliares para trabalhar com diferentes tipos de entidades.
"""

import math
from typing import List, Tuple, Optional, Dict, Any
from dataclasses import dataclass
from enum import Enum


class EntityType(Enum):
    """Tipos de entidades CAD suportadas."""
    LINE = "LINE"
    POLYLINE = "POLYLINE"
    LWPOLYLINE = "LWPOLYLINE"
    POINT = "POINT"
    ARC = "ARC"
    CIRCLE = "CIRCLE"


@dataclass
class Point3D:
    """Representa um ponto 3D no espaço."""
    x: float
    y: float
    z: float = 0.0
    
    def distance_to(self, other: 'Point3D') -> float:
        """Calcula a distância euclidiana até outro ponto."""
        return math.sqrt(
            (self.x - other.x) ** 2 +
            (self.y - other.y) ** 2 +
            (self.z - other.z) ** 2
        )
    
    def is_close_to(self, other: 'Point3D', tolerance: float = 0.001) -> bool:
        """Verifica se este ponto está próximo a outro dentro de uma tolerância."""
        return self.distance_to(other) <= tolerance
    
    def to_tuple(self) -> Tuple[float, float, float]:
        """Converte para tupla (x, y, z)."""
        return (self.x, self.y, self.z)
    
    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Point3D):
            return False
        return self.is_close_to(other, tolerance=1e-9)
    
    def __hash__(self) -> int:
        # Arredonda para facilitar hash de pontos próximos
        return hash((round(self.x, 6), round(self.y, 6), round(self.z, 6)))


@dataclass
class CadEntity:
    """Classe base para entidades CAD."""
    entity_id: str
    entity_type: EntityType
    layer: str
    handle: str
    properties: Dict[str, Any]
    
    def get_bounding_box(self) -> Optional[Tuple[Point3D, Point3D]]:
        """Retorna o bounding box da entidade (min_point, max_point)."""
        raise NotImplementedError
    
    def get_points(self) -> List[Point3D]:
        """Retorna os pontos principais da entidade."""
        raise NotImplementedError
    
    def overlaps_with(self, other: 'CadEntity', tolerance: float = 0.001) -> bool:
        """Verifica se esta entidade se sobrepõe com outra."""
        raise NotImplementedError


@dataclass
class Line(CadEntity):
    """Representa uma linha."""
    start_point: Point3D
    end_point: Point3D
    
    def get_bounding_box(self) -> Tuple[Point3D, Point3D]:
        min_x = min(self.start_point.x, self.end_point.x)
        min_y = min(self.start_point.y, self.end_point.y)
        min_z = min(self.start_point.z, self.end_point.z)
        max_x = max(self.start_point.x, self.end_point.x)
        max_y = max(self.start_point.y, self.end_point.y)
        max_z = max(self.start_point.z, self.end_point.z)
        
        return (
            Point3D(min_x, min_y, min_z),
            Point3D(max_x, max_y, max_z)
        )
    
    def get_points(self) -> List[Point3D]:
        return [self.start_point, self.end_point]
    
    def length(self) -> float:
        """Retorna o comprimento da linha."""
        return self.start_point.distance_to(self.end_point)
    
    def overlaps_with(self, other: CadEntity, tolerance: float = 0.001) -> bool:
        """Verifica sobreposição com outra entidade."""
        if isinstance(other, Line):
            return lines_overlap(self, other, tolerance)
        elif isinstance(other, Polyline):
            return line_polyline_overlap(self, other, tolerance)
        # Adicionar outros casos conforme necessário
        return False


@dataclass
class Polyline(CadEntity):
    """Representa uma polilinha."""
    vertices: List[Point3D]
    is_closed: bool = False
    
    def get_bounding_box(self) -> Tuple[Point3D, Point3D]:
        if not self.vertices:
            return None
        
        min_x = min(v.x for v in self.vertices)
        min_y = min(v.y for v in self.vertices)
        min_z = min(v.z for v in self.vertices)
        max_x = max(v.x for v in self.vertices)
        max_y = max(v.y for v in self.vertices)
        max_z = max(v.z for v in self.vertices)
        
        return (
            Point3D(min_x, min_y, min_z),
            Point3D(max_x, max_y, max_z)
        )
    
    def get_points(self) -> List[Point3D]:
        return self.vertices.copy()
    
    def get_endpoints(self) -> List[Point3D]:
        """Retorna os endpoints da polilinha (início e fim)."""
        if not self.vertices:
            return []
        
        endpoints = [self.vertices[0]]
        if not self.is_closed and len(self.vertices) > 1:
            endpoints.append(self.vertices[-1])
        
        return endpoints
    
    def length(self) -> float:
        """Retorna o comprimento total da polilinha."""
        if len(self.vertices) < 2:
            return 0.0
        
        total = 0.0
        for i in range(len(self.vertices) - 1):
            total += self.vertices[i].distance_to(self.vertices[i + 1])
        
        if self.is_closed and len(self.vertices) > 2:
            total += self.vertices[-1].distance_to(self.vertices[0])
        
        return total
    
    def overlaps_with(self, other: CadEntity, tolerance: float = 0.001) -> bool:
        """Verifica sobreposição com outra entidade."""
        if isinstance(other, Polyline):
            return polylines_overlap(self, other, tolerance)
        elif isinstance(other, Line):
            return line_polyline_overlap(other, self, tolerance)
        return False


@dataclass
class Point(CadEntity):
    """Representa um ponto."""
    position: Point3D
    
    def get_bounding_box(self) -> Tuple[Point3D, Point3D]:
        return (self.position, self.position)
    
    def get_points(self) -> List[Point3D]:
        return [self.position]
    
    def overlaps_with(self, other: CadEntity, tolerance: float = 0.001) -> bool:
        """Verifica se este ponto está sobre outra entidade."""
        if isinstance(other, Point):
            return self.position.is_close_to(other.position, tolerance)
        elif isinstance(other, Line):
            return point_on_line(self.position, other, tolerance)
        elif isinstance(other, Polyline):
            return point_on_polyline(self.position, other, tolerance)
        return False


@dataclass
class Arc(CadEntity):
    """Representa um arco."""
    center: Point3D
    radius: float
    start_angle: float  # em radianos
    end_angle: float    # em radianos
    
    def get_bounding_box(self) -> Tuple[Point3D, Point3D]:
        # Implementação simplificada - bounding box do círculo completo
        return (
            Point3D(self.center.x - self.radius, self.center.y - self.radius, self.center.z),
            Point3D(self.center.x + self.radius, self.center.y + self.radius, self.center.z)
        )
    
    def get_points(self) -> List[Point3D]:
        # Retorna centro, início e fim do arco
        start_point = Point3D(
            self.center.x + self.radius * math.cos(self.start_angle),
            self.center.y + self.radius * math.sin(self.start_angle),
            self.center.z
        )
        end_point = Point3D(
            self.center.x + self.radius * math.cos(self.end_angle),
            self.center.y + self.radius * math.sin(self.end_angle),
            self.center.z
        )
        return [self.center, start_point, end_point]
    
    def overlaps_with(self, other: CadEntity, tolerance: float = 0.001) -> bool:
        """Verifica sobreposição com outra entidade."""
        if isinstance(other, Circle):
            return arcs_overlap_circles(self, other, tolerance)
        elif isinstance(other, Arc):
            return arcs_overlap(self, other, tolerance)
        return False


@dataclass
class Circle(CadEntity):
    """Representa um círculo."""
    center: Point3D
    radius: float
    
    def get_bounding_box(self) -> Tuple[Point3D, Point3D]:
        return (
            Point3D(self.center.x - self.radius, self.center.y - self.radius, self.center.z),
            Point3D(self.center.x + self.radius, self.center.y + self.radius, self.center.z)
        )
    
    def get_points(self) -> List[Point3D]:
        return [self.center]
    
    def overlaps_with(self, other: CadEntity, tolerance: float = 0.001) -> bool:
        """Verifica sobreposição com outra entidade."""
        if isinstance(other, Circle):
            return circles_overlap(self, other, tolerance)
        elif isinstance(other, Arc):
            return arcs_overlap_circles(other, self, tolerance)
        return False


# Funções de detecção de sobreposição

def lines_overlap(line1: Line, line2: Line, tolerance: float = 0.001) -> bool:
    """
    Verifica se duas linhas se sobrepõem.
    Considera sobreposição quando as linhas são colineares e se interceptam.
    """
    # Verifica se as linhas são colineares
    if not are_lines_colinear(line1, line2, tolerance):
        return False
    
    # Projeta os pontos da linha2 na linha1 e verifica sobreposição
    dir_vector = Point3D(
        line1.end_point.x - line1.start_point.x,
        line1.end_point.y - line1.start_point.y,
        line1.end_point.z - line1.start_point.z
    )
    
    length_sq = dir_vector.x**2 + dir_vector.y**2 + dir_vector.z**2
    if length_sq < tolerance:
        # Linha1 é muito curta
        return line1.start_point.is_close_to(line2.start_point, tolerance) or \
               line1.start_point.is_close_to(line2.end_point, tolerance)
    
    # Parâmetros de projeção
    t2_start = project_point_on_line(line2.start_point, line1, tolerance)
    t2_end = project_point_on_line(line2.end_point, line1, tolerance)
    
    # Normaliza para [0, 1]
    t2_start = max(0, min(1, t2_start))
    t2_end = max(0, min(1, t2_end))
    
    # Verifica se há sobreposição no intervalo [0, 1]
    return not (t2_end < 0 or t2_start > 1)


def are_lines_colinear(line1: Line, line2: Line, tolerance: float = 0.001) -> bool:
    """Verifica se duas linhas são colineares."""
    # Vetor diretor da linha1
    v1 = Point3D(
        line1.end_point.x - line1.start_point.x,
        line1.end_point.y - line1.start_point.y,
        line1.end_point.z - line1.start_point.z
    )
    
    # Vetor diretor da linha2
    v2 = Point3D(
        line2.end_point.x - line2.start_point.x,
        line2.end_point.y - line2.start_point.y,
        line2.end_point.z - line2.start_point.z
    )
    
    # Produto cruzado deve ser próximo de zero para linhas paralelas
    cross = Point3D(
        v1.y * v2.z - v1.z * v2.y,
        v1.z * v2.x - v1.x * v2.z,
        v1.x * v2.y - v1.y * v2.x
    )
    
    cross_magnitude = math.sqrt(cross.x**2 + cross.y**2 + cross.z**2)
    v1_magnitude = math.sqrt(v1.x**2 + v1.y**2 + v1.z**2)
    v2_magnitude = math.sqrt(v2.x**2 + v2.y**2 + v2.z**2)
    
    if v1_magnitude < tolerance or v2_magnitude < tolerance:
        return False
    
    # Normaliza o produto cruzado
    if cross_magnitude / (v1_magnitude * v2_magnitude) > tolerance:
        return False
    
    # Verifica se um ponto da linha2 está na linha1
    return point_on_line(line2.start_point, line1, tolerance)


def project_point_on_line(point: Point3D, line: Line, tolerance: float = 0.001) -> float:
    """
    Projeta um ponto na linha e retorna o parâmetro t (0 = start, 1 = end).
    """
    dir_vector = Point3D(
        line.end_point.x - line.start_point.x,
        line.end_point.y - line.start_point.y,
        line.end_point.z - line.start_point.z
    )
    
    point_vector = Point3D(
        point.x - line.start_point.x,
        point.y - line.start_point.y,
        point.z - line.start_point.z
    )
    
    length_sq = dir_vector.x**2 + dir_vector.y**2 + dir_vector.z**2
    if length_sq < tolerance:
        return 0.0
    
    t = (point_vector.x * dir_vector.x + 
         point_vector.y * dir_vector.y + 
         point_vector.z * dir_vector.z) / length_sq
    
    return t


def point_on_line(point: Point3D, line: Line, tolerance: float = 0.001) -> bool:
    """Verifica se um ponto está sobre uma linha."""
    t = project_point_on_line(point, line, tolerance)
    
    if t < -tolerance or t > 1 + tolerance:
        return False
    
    # Ponto projetado na linha
    projected = Point3D(
        line.start_point.x + t * (line.end_point.x - line.start_point.x),
        line.start_point.y + t * (line.end_point.y - line.start_point.y),
        line.start_point.z + t * (line.end_point.z - line.start_point.z)
    )
    
    return point.is_close_to(projected, tolerance)


def polylines_overlap(poly1: Polyline, poly2: Polyline, tolerance: float = 0.001) -> bool:
    """Verifica se duas polilinhas se sobrepõem."""
    # Verifica sobreposição segmento por segmento
    vertices1 = poly1.vertices
    vertices2 = poly2.vertices
    
    for i in range(len(vertices1) - 1):
        segment1 = Line(
            entity_id=f"{poly1.entity_id}_seg{i}",
            entity_type=EntityType.LINE,
            layer=poly1.layer,
            handle=poly1.handle,
            properties={},
            start_point=vertices1[i],
            end_point=vertices1[i + 1]
        )
        
        for j in range(len(vertices2) - 1):
            segment2 = Line(
                entity_id=f"{poly2.entity_id}_seg{j}",
                entity_type=EntityType.LINE,
                layer=poly2.layer,
                handle=poly2.handle,
                properties={},
                start_point=vertices2[j],
                end_point=vertices2[j + 1]
            )
            
            if lines_overlap(segment1, segment2, tolerance):
                return True
    
    # Verifica fechamento se ambas são fechadas
    if poly1.is_closed and poly2.is_closed:
        last_segment1 = Line(
            entity_id=f"{poly1.entity_id}_last",
            entity_type=EntityType.LINE,
            layer=poly1.layer,
            handle=poly1.handle,
            properties={},
            start_point=vertices1[-1],
            end_point=vertices1[0]
        )
        
        for j in range(len(vertices2) - 1):
            segment2 = Line(
                entity_id=f"{poly2.entity_id}_seg{j}",
                entity_type=EntityType.LINE,
                layer=poly2.layer,
                handle=poly2.handle,
                properties={},
                start_point=vertices2[j],
                end_point=vertices2[j + 1]
            )
            
            if lines_overlap(last_segment1, segment2, tolerance):
                return True
    
    return False


def line_polyline_overlap(line: Line, polyline: Polyline, tolerance: float = 0.001) -> bool:
    """Verifica se uma linha se sobrepõe com uma polilinha."""
    vertices = polyline.vertices
    
    for i in range(len(vertices) - 1):
        segment = Line(
            entity_id=f"{polyline.entity_id}_seg{i}",
            entity_type=EntityType.LINE,
            layer=polyline.layer,
            handle=polyline.handle,
            properties={},
            start_point=vertices[i],
            end_point=vertices[i + 1]
        )
        
        if lines_overlap(line, segment, tolerance):
            return True
    
    # Verifica segmento de fechamento
    if polyline.is_closed and len(vertices) > 2:
        last_segment = Line(
            entity_id=f"{polyline.entity_id}_last",
            entity_type=EntityType.LINE,
            layer=polyline.layer,
            handle=polyline.handle,
            properties={},
            start_point=vertices[-1],
            end_point=vertices[0]
        )
        
        if lines_overlap(line, last_segment, tolerance):
            return True
    
    return False


def point_on_polyline(point: Point3D, polyline: Polyline, tolerance: float = 0.001) -> bool:
    """Verifica se um ponto está sobre uma polilinha."""
    vertices = polyline.vertices
    
    for i in range(len(vertices) - 1):
        segment = Line(
            entity_id=f"{polyline.entity_id}_seg{i}",
            entity_type=EntityType.LINE,
            layer=polyline.layer,
            handle=polyline.handle,
            properties={},
            start_point=vertices[i],
            end_point=vertices[i + 1]
        )
        
        if point_on_line(point, segment, tolerance):
            return True
    
    return False


def circles_overlap(circle1: Circle, circle2: Circle, tolerance: float = 0.001) -> bool:
    """Verifica se dois círculos se sobrepõem (são coincidentes)."""
    if not circle1.center.is_close_to(circle2.center, tolerance):
        return False
    
    return abs(circle1.radius - circle2.radius) <= tolerance


def arcs_overlap(arc1: Arc, arc2: Arc, tolerance: float = 0.001) -> bool:
    """Verifica se dois arcos se sobrepõem."""
    # Primeiro verifica se estão no mesmo círculo
    if not arc1.center.is_close_to(arc2.center, tolerance):
        return False
    
    if abs(arc1.radius - arc2.radius) > tolerance:
        return False
    
    # Verifica sobreposição angular (implementação simplificada)
    # Uma implementação completa precisaria normalizar ângulos e verificar interseção
    return True


def arcs_overlap_circles(arc: Arc, circle: Circle, tolerance: float = 0.001) -> bool:
    """Verifica se um arco se sobrepõe com um círculo."""
    if not arc.center.is_close_to(circle.center, tolerance):
        return False
    
    return abs(arc.radius - circle.radius) <= tolerance


def bounding_boxes_overlap(bbox1: Tuple[Point3D, Point3D], 
                          bbox2: Tuple[Point3D, Point3D], 
                          tolerance: float = 0.001) -> bool:
    """Verifica se dois bounding boxes se sobrepõem."""
    min1, max1 = bbox1
    min2, max2 = bbox2
    
    return not (max1.x < min2.x - tolerance or min1.x > max2.x + tolerance or
                max1.y < min2.y - tolerance or min1.y > max2.y + tolerance or
                max1.z < min2.z - tolerance or min1.z > max2.z + tolerance)
