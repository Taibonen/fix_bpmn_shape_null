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

def fix_bpmn_shapes_and_edges(content):
    """
    Corrige todos los shape_null y actualiza las referencias en edges
    """
    
    # Diccionario para mapear bpmnElement -> nuevo shape ID
    shape_id_map = {}
    shapes_fixed = 0
    
    print("🔧 Paso 1: Corrigiendo BPMNShape elementos...")
    
    # Patrón para encontrar BPMNShape con shape_null
    shape_pattern = r'<bpmndi:BPMNShape\s+id="shape_null"\s+bpmnElement="([^"]+)"'
    
    def replace_shape(match):
        nonlocal shapes_fixed
        bpmn_element = match.group(1)
        # Crear nuevo ID basado en el bpmnElement (quitar el _ inicial si existe)
        clean_element = bpmn_element.lstrip('_')
        new_shape_id = f"shape_{clean_element}"
        
        # Guardar el mapeo para corregir edges después
        shape_id_map[bpmn_element] = new_shape_id
        
        shapes_fixed += 1
        return f'<bpmndi:BPMNShape id="{new_shape_id}" bpmnElement="{bpmn_element}"'
    
    # Reemplazar todos los shape_null en BPMNShape
    content = re.sub(shape_pattern, replace_shape, content)
    print(f"   ✓ {shapes_fixed} BPMNShape corregidos")
    
    if shapes_fixed == 0:
        print("   ℹ No se encontraron shape_null para corregir")
        return content
    
    # Paso 2: Corregir edges que referencian shape_null
    print("\n🔧 Paso 2: Corrigiendo BPMNEdge referencias...")
    
    edges_fixed = 0
    
    # Necesitamos encontrar a qué bpmnElement corresponde cada edge
    # Para eso, buscamos el edge completo y miramos sus waypoints para inferir la conexión
    
    # Patrón para edges completos que contienen shape_null
    edge_block_pattern = r'(<bpmndi:BPMNEdge\s+id="[^"]*shape_null[^"]*"\s+bpmnElement="([^"]+)"[^>]*>)(.*?)(</bpmndi:BPMNEdge>)'
    
    def replace_edge_block(match):
        nonlocal edges_fixed
        edge_opening = match.group(1)  # <bpmndi:BPMNEdge ...>
        edge_bpmn_element = match.group(2)  # bpmnElement del edge
        edge_content = match.group(3)  # waypoints, etc.
        edge_closing = match.group(4)  # </bpmndi:BPMNEdge>
        
        # Extraer el ID actual del edge
        id_match = re.search(r'id="([^"]+)"', edge_opening)
        if not id_match:
            return match.group(0)
        
        old_edge_id = id_match.group(1)
        new_edge_id = old_edge_id
        
        # Analizar el ID del edge para identificar origen y destino
        # Formatos típicos:
        # - edge_shape_XXX_to_shape_null
        # - edge_shape_null_to_shape_YYY
        
        # Buscar referencias a shape_null y reemplazarlas
        if '_to_shape_null' in old_edge_id:
            # El destino es shape_null - necesitamos encontrar cuál
            # Buscar el shape de origen
            from_match = re.search(r'edge_(shape_[^_]+(?:_[^_]+)*?)_to_shape_null', old_edge_id)
            if from_match:
                from_shape_id = from_match.group(1)
                
                # Intentar inferir el destino del edge mirando su bpmnElement
                # Buscamos qué shape corresponde al endpoint del edge
                to_shape_id = find_destination_shape(edge_content, shape_id_map, edge_bpmn_element)
                
                if to_shape_id:
                    new_edge_id = f"edge_{from_shape_id}_to_{to_shape_id}"
                else:
                    # Si no podemos inferir, usar el bpmnElement del edge
                    new_edge_id = old_edge_id.replace('shape_null', f'shape_auto_{edges_fixed}')
        
        elif 'edge_shape_null_to_' in old_edge_id:
            # El origen es shape_null
            to_match = re.search(r'edge_shape_null_to_(shape_.+)', old_edge_id)
            if to_match:
                to_shape_id = to_match.group(1)
                
                # Intentar inferir el origen
                from_shape_id = find_source_shape(edge_content, shape_id_map, edge_bpmn_element)
                
                if from_shape_id:
                    new_edge_id = f"edge_{from_shape_id}_to_{to_shape_id}"
                else:
                    new_edge_id = old_edge_id.replace('shape_null', f'shape_auto_{edges_fixed}')
        
        else:
            # Otros casos con shape_null en medio
            new_edge_id = old_edge_id.replace('shape_null', f'shape_auto_{edges_fixed}')
        
        # Construir el nuevo edge
        new_edge_opening = edge_opening.replace(f'id="{old_edge_id}"', f'id="{new_edge_id}"')
        
        edges_fixed += 1
        return new_edge_opening + edge_content + edge_closing
    
    content = re.sub(edge_block_pattern, replace_edge_block, content, flags=re.DOTALL)
    print(f"   ✓ {edges_fixed} BPMNEdge corregidos")
    
    return content

def find_destination_shape(edge_content, shape_id_map, edge_bpmn_element):
    """
    Intenta inferir el shape de destino analizando los waypoints del edge
    """
    # Esta es una aproximación - en un edge, el último waypoint suele ser el destino
    # Pero sin más contexto es difícil saber exactamente qué shape es
    # Por ahora retornamos None para usar el fallback
    return None

def find_source_shape(edge_content, shape_id_map, edge_bpmn_element):
    """
    Intenta inferir el shape de origen analizando los waypoints del edge
    """
    return None

def validate_no_shape_null(content):
    """Valida que no queden shape_null en el contenido"""
    count = content.count('shape_null')
    
    if count > 0:
        print(f"\n⚠️  ADVERTENCIA: Aún quedan {count} ocurrencias de 'shape_null'")
        # Buscar dónde están
        lines = content.split('\n')
        for i, line in enumerate(lines, 1):
            if 'shape_null' in line:
                print(f"   Línea {i}: {line.strip()[:80]}...")
        return False
    return True

def validate_unique_ids(content):
    """Valida que todos los IDs sean únicos"""
    # Buscar todos los IDs en elementos BPMN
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
    
    # Contar shape_null antes
    count_before = content.count('shape_null')
    print(f"   Encontradas {count_before} ocurrencias de 'shape_null'\n")
    
    if count_before == 0:
        print("✅ El archivo no tiene problemas con 'shape_null'")
        print("   No se requiere corrección\n")
        sys.exit(0)
    
    # Hacer backup
    backup_file = input_file.with_suffix('.bpmn.backup')
    try:
        backup_file.write_text(content, encoding='utf-8')
        print(f"💾 Backup creado: {backup_file.name}\n")
    except Exception as e:
        print(f"❌ Error creando backup: {e}")
        sys.exit(1)
    
    # Corregir
    print("-" * 70)
    try:
        fixed_content = fix_bpmn_shapes_and_edges(content)
    except Exception as e:
        print(f"\n❌ Error durante la corrección: {e}")
        print("   El archivo original no ha sido modificado")
        sys.exit(1)
    
    print("-" * 70)
    
    # Contar después
    count_after = fixed_content.count('shape_null')
    
    print(f"\n📊 Resumen:")
    print(f"   • Antes:   {count_before} ocurrencias de 'shape_null'")
    print(f"   • Después: {count_after} ocurrencias de 'shape_null'")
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
        print("   2. Sube el archivo a Business Central")
        print("   3. Verifica el diagrama visualmente")
        print("   4. NO uses la vista 'Diagram' para editar")
        print("   5. Haz cambios solo en la vista 'Source'")
    else:
        print("⚠️  CORRECCIÓN PARCIAL")
        if count_after > 0:
            print(f"   • Aún quedan {count_after} 'shape_null'")
        if not unique_ids:
            print("   • Hay IDs duplicados")
        print("\n💡 Recomendaciones:")
        print("   • Revisa manualmente los casos restantes")
        print("   • Considera regenerar el diagrama en Business Central")
        print("   • Contacta al equipo de soporte si el problema persiste")
    
    print("="*70 + "\n")
    
    # Código de salida
    sys.exit(0 if (count_after == 0 and unique_ids) else 1)

if __name__ == "__main__":
    main()