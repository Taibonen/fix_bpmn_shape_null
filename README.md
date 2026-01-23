$ python fix_bpmn_shape_null.py mi-proceso.bpmn

======================================================================
  BPMN Shape Null Fixer - Corrector genérico de IDs duplicados
======================================================================

📂 Archivo: mi-proceso.bpmn
📍 Ruta: /home/user/proyectos/mi-proceso.bpmn

📖 Leyendo archivo...
   Encontradas 6 ocurrencias de 'shape_null'

💾 Backup creado: mi-proceso.bpmn.backup

----------------------------------------------------------------------
🔧 Paso 1: Corrigiendo BPMNShape elementos...
   ✓ 6 BPMNShape corregidos

🔧 Paso 2: Corrigiendo BPMNEdge referencias...
   ✓ 8 BPMNEdge corregidos
----------------------------------------------------------------------

📊 Resumen:
   • Antes:   6 ocurrencias de 'shape_null'
   • Después: 0 ocurrencias de 'shape_null'
   • Eliminadas: 6

🔍 Validando resultado...

💾 Archivo corregido guardado: mi-proceso.bpmn

======================================================================
✅ CORRECCIÓN EXITOSA

📋 Siguientes pasos:
   1. Revisa el archivo: mi-proceso.bpmn
      1.1. Si necesitas el original, restaura desde: mi-proceso.bpmn.backup
   2. Sube el archivo a Business Central
   3. Verifica el diagrama visualmente
   4. NO uses la vista 'Diagram' para editar
   5. Haz cambios solo en la vista 'Source'
======================================================================