#!/usr/bin/env python3

#-----------------------------------------------------------------------------
# Script genérico para corregir IDs 'shape_null' duplicados en archivos BPMN de jBPM
# Corrige tanto BPMNShape como BPMNEdge manteniendo las posiciones exactas del diagrama.
#
# Uso: python fix_bpmn_shape_null.py archivo.bpmn
#-----------------------------------------------------------------------------

# Expresiones regulares -> Para buscar y reemplazar patrones en el XML
import re
# Manejo de argumentos y salida del script
import sys
# Manejo de rutas de archivos
from pathlib import Path
# Para contar ocurrencias de IDs
from collections import defaultdict


#-------------------------------------------------------------------------------
# Extrae todos los shapes y crea un mapeo de bpmnElement -> shape_id
#   -> content : contenido del archivo BPMN
#   <- shape_map : diccionario {bpmnElement: shape_id}
#-------------------------------------------------------------------------------
def extract_all_shapes(content):

    shape_map = {}
    
    # Patrón para encontrar TODOS los BPMNShape (incluidos los que ya tienen ID correcto)
    all_shapes_pattern = r'<bpmndi:BPMNShape\s+id="([^"]+)"\s+bpmnElement="([^"]+)"'
    
    for match in re.finditer(all_shapes_pattern, content):
        # ID del shape -> Hace referencia al contenido del 1º paréntesis del all_shapes_pattern
        shape_id = match.group(1)
        # bpmnElement asociado -> Hace referencia al contenido del 2º paréntesis del all_shapes_pattern
        bpmn_element = match.group(2)
        # Mapear bpmnElement al shape_id
        shape_map[bpmn_element] = shape_id
    
    return shape_map


#-------------------------------------------------------------------------------
# Busca el elemento de secuencia (sequence flow) para encontrar origen y destino
#   -> content : contenido del archivo BPMN
#   -> edge_bpmn_element : bpmnElement del edge (SequenceFlow)
#   <- (sourceRef, targetRef) : IDs de los elementos de origen y destino
#-------------------------------------------------------------------------------
def find_edge_endpoints(content, edge_bpmn_element):

    # Los edges representan SequenceFlow en BPMN
    # Buscar el SequenceFlow con el bpmnElement del edge
    seq_pattern = rf'<bpmn2:sequenceFlow[^>]+id="{re.escape(edge_bpmn_element)}"[^>]*sourceRef="([^"]+)"[^>]*targetRef="([^"]+)"'
    
    # Buscar coincidencia en el contenido
    match = re.search(seq_pattern, content)
    if match:
        # return sourceRef, targetRef
        return match.group(1), match.group(2)
    
    # Intenta con el patrón alternativo (atributos en otro orden)
    seq_pattern2 = rf'<bpmn2:sequenceFlow[^>]+id="{re.escape(edge_bpmn_element)}"[^>]*targetRef="([^"]+)"[^>]*sourceRef="([^"]+)"'
    # Buscar coincidencia en el contenido
    match = re.search(seq_pattern2, content)
    if match:
        # return sourceRef, targetRef
        return match.group(2), match.group(1)
    
    return None, None

#-------------------------------------------------------------------------------
# Corrige todos los shape_null y actualiza las referencias en edges
#   -> content : contenido del archivo BPMN
#   <- content : contenido corregido del archivo BPMN
#-------------------------------------------------------------------------------
def fix_bpmn_shapes_and_edges(content):

    print("🔧 Paso 1: Corrigiendo BPMNShape elementos...")
    
    # Primero, corregir todos los shape_null en BPMNShape
    shape_pattern = r'<bpmndi:BPMNShape\s+id="shape_null"\s+bpmnElement="([^"]+)"'
    shapes_fixed = 0
    
    # --- Función para reemplazar shape_null con nuevo ID ---
    # -> match : objeto de coincidencia de re
    # <- nuevo string reemplazado
    def replace_shape(match):
        # Permite modificar la variable externa shapes_fixed
        nonlocal shapes_fixed
        bpmn_element = match.group(1)
        
        # __COMENTADO__ para probar con IDs con guiones bajos
        # Crear nuevo ID basado en el bpmnElement
        #clean_element = bpmn_element.lstrip('_')
        #new_shape_id = f"shape_{clean_element}"

        # __Susutituir por el bloque superior para IDs sin guiones bajos__
        new_shape_id = f"shape_{bpmn_element}"        
        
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
    
    # --- Función para reemplazar edge con nuevo ID ---
    # -> match : objeto de coincidencia de re
    # <- nuevo string reemplazado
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

#-------------------------------------------------------------------------------
# Valida que no queden shape_null en el contenido
#   -> content : contenido del archivo BPMN
#   <- bool : True si no quedan shape_null, False si quedan
#-------------------------------------------------------------------------------
def validate_no_shape_null(content):

    # Contar ocurrencias de 'shape_null'
    count = content.count('shape_null')
    
    if count > 0:
        print(f"\n⚠️ ADVERTENCIA: Aún quedan {count} ocurrencias de 'shape_null'")
        # Buscar dónde están
        # Dividir el contenido en líneas ('\n' como separador)
        lines = content.split('\n')
        print("   Ubicaciones:")
        for i, line in enumerate(lines, 1):
            if 'shape_null' in line:
                print(f"      Línea {i}: {line.strip()[:100]}...")
        return False
    return True


#-------------------------------------------------------------------------------
# Valida que todos los IDs sean únicos
#   -> content : contenido del archivo BPMN
#   <- bool : True si todos los IDs son únicos, False si hay duplicados
#-------------------------------------------------------------------------------
def validate_unique_ids(content):

    # Buscar todos los IDs en elementos BPMN de diagrama
    id_pattern = r'<(?:bpmndi:BPMNShape|bpmndi:BPMNEdge)\s+id="([^"]+)"'

    # Lista de todos los IDs encontrados
    ids = re.findall(id_pattern, content)
    
    # Diccionario para contar ocurrencias de cada ID
    id_counts = defaultdict(int)
    for id_val in ids:
        id_counts[id_val] += 1
    
    duplicates = {k: v for k, v in id_counts.items() if v > 1} # Filtrar solo los duplicados
    
    if duplicates:
        print("\n⚠️ ADVERTENCIA: IDs duplicados encontrados:")
        for id_val, count in duplicates.items():
            print(f"   - '{id_val}' aparece {count} veces")
        return False
    return True


#-------------------------------------------------------------------------------
# Muestra estadísticas del archivo BPMN
#   -> content : contenido del archivo BPMN
#-------------------------------------------------------------------------------
def show_statistics(content):

    # Cuenta todos los BPMNShape 
    total_shapes = len(re.findall(r'<bpmndi:BPMNShape', content))

    # Cuenta todos los BPMNEdge
    total_edges = len(re.findall(r'<bpmndi:BPMNEdge', content))

    # Cuenta todos los SequenceFlow
    total_seq_flows = len(re.findall(r'<bpmn2:sequenceFlow', content))
    
    print(f"\n📈 Estadísticas del archivo:")
    print(f"   • Total BPMNShape: {total_shapes}")
    print(f"   • Total BPMNEdge: {total_edges}")
    print(f"   • Total SequenceFlow: {total_seq_flows}")


#-------------------------------------------------------------------------------
# Este es el metodo principal
#-------------------------------------------------------------------------------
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
    
    # Ruta del archivo BPMN que se va a corregir
    input_file = Path(sys.argv[1])
    
    # Comprueba que el archivo existe
    if not input_file.exists():
        print(f"❌ Error: El archivo '{input_file}' no existe")
        sys.exit(1)
    
    # Comprueba que el archivo tiene extensión .bpmn
    if not input_file.suffix.lower() == '.bpmn':
        print(f"⚠️ Advertencia: El archivo no tiene extensión .bpmn")
        response = input("¿Continuar de todas formas? (s/n): ")
        if response.lower() != 's':
            sys.exit(0)
    
    print(f"📂 Archivo: {input_file.name}")
    print(f"📍 Ruta: {input_file.absolute()}\n")
    
    # Leer el archivo
    print("📖 Leyendo archivo...")
    try:
        # Lee el fichero como texto UTF-8
        content = input_file.read_text(encoding='utf-8')
    except Exception as e:
        print(f"❌ Error leyendo el archivo: {e}")
        sys.exit(1)
    
    # Mostrar estadísticas iniciales
    show_statistics(content)
    
    # Contar shape_null antes de la corrección
    count_before = content.count('shape_null')
    print(f"\n🔍 Análisis inicial:")
    print(f"   • Ocurrencias de 'shape_null': {count_before}")
    
    if count_before == 0:
        print("\n✅ El archivo no tiene problemas con 'shape_null'")
        print("   No se requiere corrección\n")
        sys.exit(0)
    

    backup_file = input_file.with_suffix('.bpmn.backup')
    try:
        backup_file.write_text(content, encoding='utf-8')
        print(f"\n💾 Backup creado: {backup_file.name}\n")
    except Exception as e:
        print(f"❌ Error creando backup: {e}")
        sys.exit(1)
    
    # Empezar la corrección del archivo bpmn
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
    
    # Contar después de la corrección
    count_after = fixed_content.count('shape_null')
    
    print(f"\n📊 Resumen:")
    print(f"   • Antes:      {count_before} ocurrencias de 'shape_null'")
    print(f"   • Después:    {count_after} ocurrencias de 'shape_null'")
    print(f"   • Eliminadas: {count_before - count_after}")
    
    # Validaciones
    print("\n🔍 Validando resultado...")

    # Verifica que no queden shape_null usando la función definida
    no_shape_null = validate_no_shape_null(fixed_content)

    # Verifica que todos los IDs sean únicos usando la función definida
    unique_ids = validate_unique_ids(fixed_content) 
    
    # Guardar en el archivo original (sobrescribir)
    try:
        # Guarda el fichero corregido como UTF-8 en el archivo original
        input_file.write_text(fixed_content, encoding='utf-8')
        print(f"\n💾 Archivo original actualizado: {input_file.name}")
    except Exception as e:
        print(f"\n❌ Error guardando archivo corregido: {e}")
        sys.exit(1)
    
    # Resultado final
    print("\n" + "="*70)
    if count_after == 0 and no_shape_null and unique_ids:
        print("✅ CORRECCIÓN EXITOSA")
        print("\n📋 Siguientes pasos:")
        print(f"   1. Revisa el archivo corregido: {input_file.name}")
        print(f"   2. Si necesitas el original, restaura desde: {backup_file.name}")
        print("   3. Sube el archivo corregido a Business Central")
        print("   4. Verifica el diagrama visualmente")
        print("   5. NO uses la vista 'Diagram' para editar")
        print("   6. Haz cambios solo en la vista 'Source'")
    else:
        print("⚠️ CORRECCIÓN PARCIAL")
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

#-------------------------------------------------------------------------------
# Ejecuta el metodo principal si se llama directamente al script. Si se importa, no hace nada.
#-------------------------------------------------------------------------------
if __name__ == "__main__":
    main()