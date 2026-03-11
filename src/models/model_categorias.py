from src.config.mongo_connection import get_mongo_connection
from src.config.mysql_connection import get_mysql_connection


def _normalizar_texto(valor):
  return " ".join(valor.strip().lower().split())


class Categoria:

  @staticmethod
  def listar_categorias():
    connection = get_mysql_connection()
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          "SELECT idcategoria, categoria FROM categoria ORDER BY idcategoria DESC"
        )
        return cursor.fetchall()
    finally:
      connection.close()

  @staticmethod
  def obtener_categoria(categoria_id):
    if not categoria_id:
      return None

    connection = get_mysql_connection()
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          "SELECT idcategoria, categoria FROM categoria WHERE idcategoria = %s",
          (categoria_id,),
        )
        return cursor.fetchone()
    finally:
      connection.close()

  @staticmethod
  def guardar_categoria(nombre, categoria_id=None):
    nombre = nombre.strip()
    if not nombre:
      return False, "Debe ingresar el nombre de la categoría."

    nombre_normalizado = _normalizar_texto(nombre)
    db = get_mongo_connection()
    coleccion = db.categoria
    coleccion_productos = db.producto
    mongo_anterior = None
    mongo_nuevo = None
    operacion_actualizacion = bool(categoria_id)

    connection = get_mysql_connection()
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          "SELECT idcategoria FROM categoria WHERE categoria = %s AND idcategoria <> %s",
          (nombre, categoria_id or 0),
        )
        duplicado = cursor.fetchone()
        if duplicado:
          connection.rollback()
          return False, "Ya existe una categoría con ese nombre."

        if categoria_id:
          cursor.execute(
            "SELECT * FROM categoria WHERE idcategoria = %s",
            (categoria_id,),
          )
          existente = cursor.fetchone()
          if not existente:
            connection.rollback()
            return False, "La categoría que intenta editar no existe."

          cursor.execute(
            "UPDATE categoria SET categoria = %s WHERE idcategoria = %s",
            (nombre, categoria_id),
          )
          mysql_id = categoria_id
        else:
          cursor.execute(
            "SELECT * FROM categoria WHERE categoria = %s",
            (nombre,),
          )
          existente = cursor.fetchone()
          if existente:
            mysql_id = existente["idcategoria"]
            operacion_actualizacion = True
          else:
            cursor.execute(
              "INSERT INTO categoria (categoria) VALUES (%s)",
              (nombre,),
            )
            mysql_id = cursor.lastrowid

        filtro_mongo = {
          "$or": [
            {"mysql_id": mysql_id},
            {"nombre_normalizado": nombre_normalizado},
          ]
        }
        mongo_anterior = coleccion.find_one(filtro_mongo)
        mongo_nuevo = {
          "mysql_id": mysql_id,
          "categoria": nombre,
          "nombre_normalizado": nombre_normalizado,
        }

        coleccion.update_one(filtro_mongo, {"$set": mongo_nuevo}, upsert=True)
        coleccion_productos.update_many(
          {"idcategoria": mysql_id},
          {"$set": {"categoria": nombre}},
        )
        connection.commit()
    except Exception:
      connection.rollback()
      if mongo_nuevo:
        if mongo_anterior:
          coleccion.replace_one({"_id": mongo_anterior["_id"]}, mongo_anterior, upsert=True)
          coleccion_productos.update_many(
            {"idcategoria": mongo_anterior["mysql_id"]},
            {"$set": {"categoria": mongo_anterior["categoria"]}},
          )
        else:
          coleccion.delete_many({"mysql_id": mongo_nuevo["mysql_id"]})
      raise
    finally:
      connection.close()

    accion = "actualizada" if operacion_actualizacion else "creada"
    return True, f"Categoría {accion} y sincronizada en MySQL y MongoDB."

  @staticmethod
  def eliminar_categoria(categoria_id):
    connection = get_mysql_connection()
    db = get_mongo_connection()
    coleccion = db.categoria
    mongo_anterior = None

    try:
      with connection.cursor() as cursor:
        cursor.execute(
          "SELECT idcategoria, categoria FROM categoria WHERE idcategoria = %s",
          (categoria_id,),
        )
        categoria = cursor.fetchone()
        if not categoria:
          connection.rollback()
          return False, "La categoría no existe."

        cursor.execute(
          "SELECT idproducto FROM producto WHERE idcategoria = %s LIMIT 1",
          (categoria_id,),
        )
        producto_relacionado = cursor.fetchone()
        if producto_relacionado:
          connection.rollback()
          return False, "No se puede eliminar la categoría porque tiene productos relacionados."

        filtro_mongo = {
          "$or": [
            {"mysql_id": categoria_id},
            {"nombre_normalizado": _normalizar_texto(categoria["categoria"])}
          ]
        }
        mongo_anterior = list(coleccion.find(filtro_mongo))

        cursor.execute("DELETE FROM categoria WHERE idcategoria = %s", (categoria_id,))
        coleccion.delete_many(filtro_mongo)
        connection.commit()
    except Exception:
      connection.rollback()
      if mongo_anterior:
        coleccion.insert_many(mongo_anterior)
      raise
    finally:
      connection.close()

    return True, "Categoría eliminada de MySQL y MongoDB."