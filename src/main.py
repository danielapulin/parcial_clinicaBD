from datetime import date, time
from peewee import *

# Conexión a la base de datos MySQL
db = MySQLDatabase(
    'clinica_privada',
    user='admin_clinica',
    password='AdminClave2026*',
    host='localhost',
    port=3306
)

class BaseModel(Model):
    class Meta:
        database = db

class Especialidad(BaseModel):
    id_especialidad = AutoField()
    nombre_especialidad = CharField(max_length=100)

    class Meta:
        table_name = 'Especialidad'

class Paciente(BaseModel):
    id_paciente = AutoField()
    nombre = CharField(max_length=50)
    apellido = CharField(max_length=50)
    dni = CharField(max_length=20, unique=True)
    fecha_nacimiento = DateField(null=True)
    telefono = CharField(max_length=20, null=True)
    email = CharField(max_length=100, null=True)
    cobertura_medica = CharField(max_length=50, null=True)
    domicilio = CharField(max_length=150, null=True)

    class Meta:
        table_name = 'Paciente'

class Medico(BaseModel):
    id_medico = AutoField()
    nombre = CharField(max_length=50)
    apellido = CharField(max_length=50)
    matricula = CharField(max_length=50, unique=True)
    id_especialidad = ForeignKeyField(Especialidad, backref='medicos', column_name='id_especialidad')

    class Meta:
        table_name = 'Medico'

class Consultorio(BaseModel):
    id_consultorio = AutoField()
    numero = IntegerField()
    descripcion = CharField(max_length=100, null=True)
    id_especialidad = ForeignKeyField(Especialidad, backref='consultorios', column_name='id_especialidad', null=True)

    class Meta:
        table_name = 'Consultorio'

class Turno(BaseModel):
    id_turno = AutoField()
    fecha = DateField()
    hora = TimeField()
    estado = CharField(max_length=30)
    id_paciente = ForeignKeyField(Paciente, backref='turnos', column_name='id_paciente')
    id_medico = ForeignKeyField(Medico, backref='turnos', column_name='id_medico')
    id_consultorio = ForeignKeyField(Consultorio, backref='turnos', column_name='id_consultorio')

    class Meta:
        table_name = 'Turno'


db.connect()

# ==============================================================================
# 1. INSERT COMPLEJO + TRANSACCIÓN (COMMIT / ROLLBACK) + 2 TABLAS RELACIONADAS
# ==============================================================================
print("=== 1. INSERT CON TRANSACCIÓN (COMMIT / ROLLBACK) ===")
try:
    with db.atomic() as transaction:
        # Creamos datos maestros necesarios para respetar las FK de Turno
        esp, _ = Especialidad.get_or_create(nombre_especialidad='Cardiología')
        med, _ = Medico.get_or_create(
            matricula='MP-45890',
            defaults={'nombre': 'Carlos', 'apellido': 'Gómez', 'id_especialidad': esp}
        )
        cons, _ = Consultorio.get_or_create(
            numero=101,
            defaults={'descripcion': 'Planta Baja - Ala Norte', 'id_especialidad': esp}
        )

        # Tabla 1: Insertamos el Paciente
        paciente_nuevo = Paciente.create(
            nombre='Sofia',
            apellido='Martinez',
            dni='38999888',
            fecha_nacimiento=date(1995, 6, 15),
            telefono='2615551234',
            email='sofia.martinez@email.com',
            cobertura_medica='OSDE',
            domicilio='San Martín 1250, Mendoza'
        )

        # Tabla 2 (relacionada por FK): Insertamos múltiples Turnos asociados a ese Paciente
        turnos_data = [
            {
                'fecha': date(2026, 11, 10),
                'hora': time(9, 30),
                'estado': 'Pendiente',
                'id_paciente': paciente_nuevo,
                'id_medico': med,
                'id_consultorio': cons
            },
            {
                'fecha': date(2026, 11, 24),
                'hora': time(10, 0),
                'estado': 'Pendiente',
                'id_paciente': paciente_nuevo,
                'id_medico': med,
                'id_consultorio': cons
            }
        ]
        Turno.insert_many(turnos_data).execute()

        # Si todo sale bien, se confirma automáticamente el COMMIT al salir del bloque
        print(f"-> COMMIT exitoso: Paciente ID {paciente_nuevo.id_paciente} y 2 turnos creados.")

except Exception as e:
    # Si ocurre cualquier error (ej. DNI duplicado o fallo de FK), Peewee ejecuta ROLLBACK
    print(f"-> ROLLBACK ejecutado por error en la transacción: {e}")


# ==============================================================================
# 2. SELECT CON FUNCIONES NATIVAS (CONCAT, UPPER, COUNT) Y JOIN ENTRE TABLAS
# ==============================================================================
print("\n=== 2. SELECT CON FUNCIONES NATIVAS Y AGREGACIÓN ===")
query_resumen = (
    Paciente
    .select(
        Paciente.id_paciente,
        fn.CONCAT(Paciente.nombre, ' ', fn.UPPER(Paciente.apellido)).alias('nombre_completo'),
        Paciente.cobertura_medica,
        fn.COUNT(Turno.id_turno).alias('total_turnos')
    )
    .join(Turno, JOIN.LEFT_OUTER)
    .group_by(Paciente.id_paciente, Paciente.nombre, Paciente.apellido, Paciente.cobertura_medica)
)

for fila in query_resumen:
    print(f"Paciente: {fila.nombre_completo} | Obra Social: {fila.cobertura_medica} | Turnos: {fila.total_turnos}")


# ==============================================================================
# 3. UPDATE COMPLEJO SOBRE 2 TABLAS RELACIONADAS CON TRANSACCIÓN Y FUNCIÓN NATIVA
# ==============================================================================
print("\n=== 3. UPDATE EN 2 TABLAS RELACIONADAS ===")
try:
    with db.atomic():
        # Tabla 1: Actualizamos cobertura y normalizamos email a minúsculas con fn.LOWER
        filas_pac = (
            Paciente
            .update(
                cobertura_medica='Swiss Medical',
                email=fn.LOWER(Paciente.email)
            )
            .where(Paciente.dni == '38999888')
            .execute()
        )

        # Tabla 2: Reprogramamos los turnos pendientes de ese paciente usando subconsulta (IN)
        subquery_paciente = Paciente.select(Paciente.id_paciente).where(Paciente.dni == '38999888')
        filas_turnos = (
            Turno
            .update(estado='Reprogramado')
            .where(
                (Turno.id_paciente.in_(subquery_paciente)) &
                (Turno.estado == 'Pendiente')
            )
            .execute()
        )
        print(f"-> COMMIT UPDATE: {filas_pac} paciente(s) y {filas_turnos} turno(s) actualizados.")

except Exception as e:
    print(f"-> ROLLBACK en UPDATE: {e}")


# ==============================================================================
# 4. DEMOSTRACIÓN EXPLÍCITA DE ROLLBACK ANTE UN ERROR DE INTEGRIDAD
# ==============================================================================
print("\n=== 4. PRUEBA DE ROLLBACK MANUAL / POR EXCEPCIÓN ===")
db.begin()  # Inicio manual de transacción
try:
    Paciente.create(nombre='Test', apellido='Rollback', dni='99999999', cobertura_medica='PAMI')
    # Forzamos un error de restricción UNIQUE (DNI repetido) para demostrar que revierte todo
    Paciente.create(nombre='Test', apellido='Duplicado', dni='99999999', cobertura_medica='PAMI')
    db.commit()
except Exception as e:
    db.rollback()
    print(f"-> ROLLBACK manual confirmado: no se guardó el registro parcial ({e}).")


# ==============================================================================
# 5. DELETE COMPLEJO EN CASCADA CONTROLADA (2 TABLAS RELACIONADAS)
# ==============================================================================
print("\n=== 5. DELETE EN 2 TABLAS RELACIONADAS (ORDEN DE INTEGRIDAD REFERENCIAL) ===")
try:
    with db.atomic():
        paciente_a_borrar = Paciente.get_or_none(Paciente.dni == '38999888')
        if paciente_a_borrar:
            # Paso 1: Eliminar primero los registros hijos en Turno (por la FK fk_turno_paciente)
            turnos_eliminados = (
                Turno
                .delete()
                .where(Turno.id_paciente == paciente_a_borrar.id_paciente)
                .execute()
            )
            # Paso 2: Ahora sí eliminar el registro padre en Paciente sin violar la FK
            paciente_eliminado = (
                Paciente
                .delete()
                .where(Paciente.id_paciente == paciente_a_borrar.id_paciente)
                .execute()
            )
            print(f"-> COMMIT DELETE: {turnos_eliminados} turno(s) y {paciente_eliminado} paciente eliminados.")
except Exception as e:
    print(f"-> ROLLBACK en DELETE: {e}")

db.close()
