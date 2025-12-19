#!/usr/bin/env python3
"""
Script genérico para corregir IDs 'shape_null' duplicados en archivos BPMN de jBPM
Corrige tanto BPMNShape como BPMNEdge manteniendo las posiciones exactas del diagrama.

Uso: python fix_bpmn_shape_null.py archivo.bpmn
"""

import re
import sys
from pathlib import Path
from collections import defaultdict

def extract_all_shapes(content):
    """
    Extrae todos los shapes y crea un mapeo de bpmnElement -> shape_id
    """
    shape_map = {}
    
    # Patrón para encontrar TODOS los BPMNShape (incluidos los que ya tienen ID correcto)
    all_shapes_pattern = r'<bpmndi:BPMNShape\s+id="([^"]+)"\s+bpmnElement="([^"]+)"'
    
    for match in re.finditer(all_shapes_pattern, content):
        shape_id = match.group(1)
        bpmn_element = match.group(2)
        shape_map[bpmn_element] = shape_id
    
    return shape_map

def find_edge_endpoints(content, edge_bpmn_element):
    """
    Busca el elemento de secuencia (sequence flow) para encontrar origen y destino
    """
    # Los edges representan SequenceFlow en BPMN
    # Buscar el SequenceFlow con el bpmnElement del edge
    seq_pattern = rf'<bpmn2:sequenceFlow[^>]+id="{re.escape(edge_bpmn_element)}"[^>]*sourceRef="([^"]+)"[^>]*targetRef="([^"]+)"'
    
    match = re.search(seq_pattern, content)
    if match:
        return match.group(1), match.group(2)  # sourceRef, targetRef
    
    # Intenta con el patrón alternativo (atributos en otro orden)
    seq_pattern2 = rf'<bpmn2:sequenceFlow[^>]+id="{re.escape(edge_bpmn_element)}"[^>]*targetRef="([^"]+)"[^>]*sourceRef="([^"]+)"'
    match = re.search(seq_pattern2, content)
    if match:
        return match.group(2), match.group(1)  # sourceRef, targetRef
    
    return None, None

def fix_bpmn_shapes_and_edges(content):
    """
    Corrige todos los shape_null y actualiza las referencias en edges
    """
    
    print("🔧 Paso 1: Corrigiendo BPMNShape elementos...")
    
    # Primero, corregir todos los shape_null en BPMNShape
    shape_pattern = r'<bpmndi:BPMNShape\s+id="shape_null"\s+bpmnElement="([^"]+)"'
    shapes_fixed = 0
    
    def replace_shape(match):
        nonlocal shapes_fixed
        bpmn_element = match.group(1)
        # Crear nuevo ID basado en el bpmnElement
        clean_element = bpmn_element.lstrip('_')
        new_shape_id = f"shape_{clean_element}"
        
        shapes_fixed += 1
        return f'<bpmndi:BPMNShape id="{new_shape_id}" bpmnElement="{bpmn_element}"'
    
    content = re.sub(shape_pattern, replace_shape, content)
    print(f"   ✓ {shapes_fixed} BPMNShape corregidos")
    
    if shapes_fixed == 0:
        print("   ℹ No se encontraron shape_null para corregir")
        return content
    
    # Ahora extraer TODOS los shapes (incluidos los recién corregidos)
    print("\n🔍 Paso 2: Extrayendo mapeo de shapes...")
    shape_map = extract_all_shapes(content)
    print(f"   ✓ Encontrados {len(shape_map)} shapes en total")
    
    # Corregir edges que referencian shape_null
    print("\n🔧 Paso 3: Corrigiendo BPMNEdge referencias...")
    
    edges_fixed = 0
    edges_not_fixed = []
    
    # Patrón para encontrar edges con shape_null en el ID
    edge_pattern = r'<bpmndi:BPMNEdge\s+id="([^"]*shape_null[^"]*)"\s+bpmnElement="([^"]+)"'
    
    def replace_edge(match):
        nonlocal edges_fixed
        old_edge_id = match.group(1)
        edge_bpmn_element = match.group(2)
        
        # Buscar el sourceRef y targetRef del sequenceFlow
        source_ref, target_ref = find_edge_endpoints(content, edge_bpmn_element)
        
        if source_ref and target_ref:
            # Obtener los shape IDs correspondientes
            source_shape_id = shape_map.get(source_ref, f"shape_{source_ref.lstrip('_')}")
            target_shape_id = shape_map.get(target_ref, f"shape_{target_ref.lstrip('_')}")
            
            # Construir el nuevo edge ID
            new_edge_id = f"edge_{source_shape_id}_to_{target_shape_id}"
            
            edges_fixed += 1
            return f'<bpmndi:BPMNEdge id="{new_edge_id}" bpmnElement="{edge_bpmn_element}"'
        else:
            # No pudimos encontrar los endpoints, marcar para reporte
            edges_not_fixed.append((old_edge_id, edge_bpmn_element))
            # Dejar el edge sin cambios
            return match.group(0)
    
    content = re.sub(edge_pattern, replace_edge, content)
    
    print(f"   ✓ {edges_fixed} BPMNEdge corregidos")
    
    if edges_not_fixed:
        print(f"   ⚠ {len(edges_not_fixed)} BPMNEdge no pudieron ser corregidos:")
        for old_id, bpmn_elem in edges_not_fixed:
            print(f"      - {old_id} (bpmnElement: {bpmn_elem})")
    
    return content

def validate_no_shape_null(content):
    """Valida que no queden shape_null en el contenido"""
    count = content.count('shape_null')
    
    if count > 0:
        print(f"\n⚠️  ADVERTENCIA: Aún quedan {count} ocurrencias de 'shape_null'")
        # Buscar dónde están
        lines = content.split('\n')
        print("   Ubicaciones:")
        for i, line in enumerate(lines, 1):
            if 'shape_null' in line:
                print(f"      Línea {i}: {line.strip()[:100]}...")
        return False
    return True

def validate_unique_ids(content):
    """Valida que todos los IDs sean únicos"""
    # Buscar todos los IDs en elementos BPMN de diagrama
    id_pattern = r'<(?:bpmndi:BPMNShape|bpmndi:BPMNEdge)\s+id="([^"]+)"'
    ids = re.findall(id_pattern, content)
    
    id_counts = defaultdict(int)
    for id_val in ids:
        id_counts[id_val] += 1
    
    duplicates = {k: v for k, v in id_counts.items() if v > 1}
    
    if duplicates:
        print("\n⚠️  ADVERTENCIA: IDs duplicados encontrados:")
        for id_val, count in duplicates.items():
            print(f"   - '{id_val}' aparece {count} veces")
        return False
    return True

def show_statistics(content):
    """Muestra estadísticas del archivo BPMN"""
    total_shapes = len(re.findall(r'<bpmndi:BPMNShape', content))
    total_edges = len(re.findall(r'<bpmndi:BPMNEdge', content))
    total_seq_flows = len(re.findall(r'<bpmn2:sequenceFlow', content))
    
    print(f"\n📈 Estadísticas del archivo:")
    print(f"   • Total BPMNShape: {total_shapes}")
    print(f"   • Total BPMNEdge: {total_edges}")
    print(f"   • Total SequenceFlow: {total_seq_flows}")

def main():
    print("\n" + "="*70)
    print("  BPMN Shape Null Fixer - Corrector genérico de IDs duplicados")
    print("="*70 + "\n")
    
    if len(sys.argv) != 2:
        print("❌ Error: Falta el archivo BPMN")
        print("\nUso:")
        print("  python fix_bpmn_shape_null.py archivo.bpmn")
        print("\nEste script corrige:")
        print("  • IDs 'shape_null' duplicados en BPMNShape")
        print("  • Referencias 'shape_null' en BPMNEdge")
        print("  • Mantiene las posiciones exactas del diagrama")
        sys.exit(1)
    
    input_file = Path(sys.argv[1])
    
    if not input_file.exists():
        print(f"❌ Error: El archivo '{input_file}' no existe")
        sys.exit(1)
    
    if not input_file.suffix.lower() == '.bpmn':
        print(f"⚠️  Advertencia: El archivo no tiene extensión .bpmn")
        response = input("¿Continuar de todas formas? (s/n): ")
        if response.lower() != 's':
            sys.exit(0)
    
    print(f"📂 Archivo: {input_file.name}")
    print(f"📍 Ruta: {input_file.absolute()}\n")
    
    # Leer el archivo
    print("📖 Leyendo archivo...")
    try:
        content = input_file.read_text(encoding='utf-8')
    except Exception as e:
        print(f"❌ Error leyendo el archivo: {e}")
        sys.exit(1)
    
    # Mostrar estadísticas iniciales
    show_statistics(content)
    
    # Contar shape_null antes
    count_before = content.count('shape_null')
    print(f"\n🔍 Análisis inicial:")
    print(f"   • Ocurrencias de 'shape_null': {count_before}")
    
    if count_before == 0:
        print("\n✅ El archivo no tiene problemas con 'shape_null'")
        print("   No se requiere corrección\n")
        sys.exit(0)
    
    # Hacer backup
    backup_file = input_file.with_suffix('.bpmn.backup')
    try:
        backup_file.write_text(content, encoding='utf-8')
        print(f"\n💾 Backup creado: {backup_file.name}\n")
    except Exception as e:
        print(f"❌ Error creando backup: {e}")
        sys.exit(1)
    
    # Corregir
    print("-" * 70)
    try:
        fixed_content = fix_bpmn_shapes_and_edges(content)
    except Exception as e:
        print(f"\n❌ Error durante la corrección: {e}")
        import traceback
        traceback.print_exc()
        print("   El archivo original no ha sido modificado")
        sys.exit(1)
    
    print("-" * 70)
    
    # Contar después
    count_after = fixed_content.count('shape_null')
    
    print(f"\n📊 Resumen:")
    print(f"   • Antes:      {count_before} ocurrencias de 'shape_null'")
    print(f"   • Después:    {count_after} ocurrencias de 'shape_null'")
    print(f"   • Eliminadas: {count_before - count_after}")
    
    # Validaciones
    print("\n🔍 Validando resultado...")
    no_shape_null = validate_no_shape_null(fixed_content)
    unique_ids = validate_unique_ids(fixed_content)
    
    # Guardar archivo corregido
    output_file = input_file.with_stem(f"{input_file.stem}_fixed")
    
    try:
        output_file.write_text(fixed_content, encoding='utf-8')
        print(f"\n💾 Archivo corregido guardado: {output_file.name}")
    except Exception as e:
        print(f"\n❌ Error guardando archivo corregido: {e}")
        sys.exit(1)
    
    # Resultado final
    print("\n" + "="*70)
    if count_after == 0 and no_shape_null and unique_ids:
        print("✅ CORRECCIÓN EXITOSA")
        print("\n📋 Siguientes pasos:")
        print(f"   1. Revisa el archivo: {output_file.name}")
        print(f"   2. Compara con el backup: {backup_file.name}")
        print("   3. Sube el archivo corregido a Business Central")
        print("   4. Verifica el diagrama visualmente")
        print("   5. NO uses la vista 'Diagram' para editar")
        print("   6. Haz cambios solo en la vista 'Source'")
    else:
        print("⚠️  CORRECCIÓN PARCIAL")
        if count_after > 0:
            print(f"   • Aún quedan {count_after} ocurrencias de 'shape_null'")
        if not unique_ids:
            print("   • Hay IDs duplicados")
        print("\n💡 Recomendaciones:")
        print("   • Revisa manualmente los casos restantes")
        print("   • Verifica que los SequenceFlow tengan sourceRef y targetRef")
        print("   • Considera regenerar el diagrama en Business Central")
    
    print("="*70 + "\n")
    
    # Código de salida
    sys.exit(0 if (count_after == 0 and unique_ids) else 1)

if __name__ == "__main__":
    main()