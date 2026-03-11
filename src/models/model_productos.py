from datetime import datetime
from decimal import Decimal, InvalidOperation

from src.config.mongo_connection import get_mongo_connection
from src.config.mysql_connection import get_mysql_connection, get_producto_brand_column


def _normalizar_texto(valor):
  return " ".join(valor.strip().lower().split())


class Producto:

  @staticmethod
  def listar_productos():
    brand_column = get_producto_brand_column()
    connection = get_mysql_connection()
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          f"""
          SELECT
            p.idproducto,
            p.producto,
            p.{brand_column} AS marca,
            p.precio,
            p.idcategoria,
            p.imagen_url,
            p.fecha_subida,
            c.categoria
          FROM producto AS p
          INNER JOIN categoria AS c ON c.idcategoria = p.idcategoria
          ORDER BY p.idproducto DESC
          """
        )
        return cursor.fetchall()
    finally:
      connection.close()

  @staticmethod
  def obtener_producto(producto_id):
    if not producto_id:
      return None

    brand_column = get_producto_brand_column()
    connection = get_mysql_connection()
    db = get_mongo_connection()
    
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          f"""
          SELECT idproducto, producto, {brand_column} AS marca, precio, idcategoria, imagen_url, descripcion
          FROM producto
          WHERE idproducto = %s
          """,
          (producto_id,),
        )
        producto_mysql = cursor.fetchone()
        if not producto_mysql:
          return None
        
        producto_mongo = db.producto.find_one({
          "$or": [
            {"mysql_id": producto_id},
            {"producto_id": producto_id}
          ]
        })
        
        if producto_mongo:
          producto_mysql["descripcion"] = producto_mongo.get("descripcion", "")
        else:
          producto_mysql["descripcion"] = ""
        
        return producto_mysql
    finally:
      connection.close()

  @staticmethod
  def listar_productos_mongo():
    Producto.sincronizar_productos_existentes()
    db = get_mongo_connection()
    productos = list(
      db.producto.find(
        {},
        {"_id": 0, "nombre_normalizado": 0},
      ).sort("mysql_id", -1)
    )
    return productos

  @staticmethod
  def sincronizar_productos_existentes():
    brand_column = get_producto_brand_column()
    connection = get_mysql_connection()
    db = get_mongo_connection()
    coleccion = db.producto

    try:
      with connection.cursor() as cursor:
        cursor.execute(
          f"""
          SELECT
            p.idproducto,
            p.producto,
            p.{brand_column} AS marca,
            p.precio,
            p.idcategoria,
            p.imagen_url,
            p.fecha_subida,
            c.categoria
          FROM producto AS p
          LEFT JOIN categoria AS c ON c.idcategoria = p.idcategoria
          ORDER BY p.idproducto
          """
        )
        productos_mysql = cursor.fetchall()
    finally:
      connection.close()

    for producto in productos_mysql:
      nombre_normalizado = _normalizar_texto(producto["producto"])
      filtro = {
        "$or": [
          {"mysql_id": producto["idproducto"]},
          {"producto_id": producto["idproducto"]},
          {"nombre_normalizado": nombre_normalizado},
          {"producto": producto["producto"]},
        ]
      }
      existente = coleccion.find_one(filtro) or {}
      documento = {
        "mysql_id": producto["idproducto"],
        "producto_id": producto["idproducto"],
        "producto": producto["producto"],
        "marca": producto["marca"],
        "precio": float(producto["precio"]),
        "idcategoria": producto["idcategoria"],
        "categoria": producto["categoria"],
        "nombre_normalizado": nombre_normalizado,
        "imagen_url": producto.get("imagen_url") or "",
        "fecha_subida": producto.get("fecha_subida"),
      }

      if existente:
        documento["descripcion"] = existente.get("descripcion", "")
      else:
        documento["descripcion"] = ""

      coleccion.update_one(filtro, {"$set": documento}, upsert=True)

  @staticmethod
  def guardar_producto(nombre, marca, precio, categoria_id, producto_id=None, imagen_url="", descripcion=""):
    nombre = nombre.strip()
    marca = marca.strip()
    imagen_url = imagen_url.strip()
    descripcion = descripcion.strip()

    if not nombre or not marca:
      return False, "Debe ingresar el nombre y la marca del producto."

    if not categoria_id:
      return False, "Debe seleccionar una categoría para el producto."

    try:
      precio_decimal = Decimal(str(precio))
    except (InvalidOperation, TypeError, ValueError):
      return False, "El precio ingresado no es válido."

    if precio_decimal < 0:
      return False, "El precio no puede ser negativo."

    nombre_normalizado = _normalizar_texto(nombre)
    db = get_mongo_connection()
    coleccion = db.producto
    mongo_anterior = None
    mongo_nuevo = None
    operacion_actualizacion = bool(producto_id)
    brand_column = get_producto_brand_column()

    connection = get_mysql_connection()
    try:
      with connection.cursor() as cursor:
        cursor.execute(
          "SELECT idcategoria, categoria FROM categoria WHERE idcategoria = %s",
          (categoria_id,),
        )
        categoria = cursor.fetchone()
        if not categoria:
          connection.rollback()
          return False, "La categoría seleccionada no existe en MySQL."

        cursor.execute(
          "SELECT idproducto FROM producto WHERE producto = %s AND idproducto <> %s",
          (nombre, producto_id or 0),
        )
        duplicado = cursor.fetchone()
        if duplicado:
          connection.rollback()
          return False, "Ya existe un producto con ese nombre."

        if producto_id:
          cursor.execute(
            "SELECT * FROM producto WHERE idproducto = %s",
            (producto_id,),
          )
          existente = cursor.fetchone()
          if not existente:
            connection.rollback()
            return False, "El producto que intenta editar no existe."

          cursor.execute(
            f"""
            UPDATE producto
            SET producto = %s, {brand_column} = %s, precio = %s, idcategoria = %s, imagen_url = %s
            WHERE idproducto = %s
            """,
            (nombre, marca, precio_decimal, categoria_id, imagen_url, producto_id),
          )
          mysql_id = producto_id
        else:
          cursor.execute(
            "SELECT * FROM producto WHERE producto = %s",
            (nombre,),
          )
          existente = cursor.fetchone()
          if existente:
            mysql_id = existente["idproducto"]
            operacion_actualizacion = True
            cursor.execute(
              f"""
              UPDATE producto
              SET {brand_column} = %s, precio = %s, idcategoria = %s, imagen_url = %s
              WHERE idproducto = %s
              """,
              (marca, precio_decimal, categoria_id, imagen_url, mysql_id),
            )
          else:
            cursor.execute(
              f"""
              INSERT INTO producto (producto, {brand_column}, precio, idcategoria, imagen_url)
              VALUES (%s, %s, %s, %s, %s)
              """,
              (nombre, marca, precio_decimal, categoria_id, imagen_url),
            )
            mysql_id = cursor.lastrowid

        filtro_mongo = {
          "$or": [
            {"mysql_id": mysql_id},
            {"producto_id": mysql_id},
            {"nombre_normalizado": nombre_normalizado},
          ]
        }
        mongo_anterior = coleccion.find_one(filtro_mongo)
        
        cursor.execute(
          "SELECT fecha_subida FROM producto WHERE idproducto = %s",
          (mysql_id,)
        )
        fecha_resultado = cursor.fetchone()
        fecha_subida_mysql = fecha_resultado["fecha_subida"] if fecha_resultado else datetime.now()
        
        mongo_nuevo = {
          "mysql_id": mysql_id,
          "producto_id": mysql_id,
          "producto": nombre,
          "marca": marca,
          "precio": float(precio_decimal),
          "idcategoria": categoria["idcategoria"],
          "categoria": categoria["categoria"],
          "nombre_normalizado": nombre_normalizado,
          "imagen_url": imagen_url,
          "descripcion": descripcion,
          "fecha_subida": fecha_subida_mysql,
        }

        coleccion.update_one(filtro_mongo, {"$set": mongo_nuevo}, upsert=True)
        connection.commit()
    except Exception:
      connection.rollback()
      if mongo_nuevo:
        if mongo_anterior:
          coleccion.replace_one({"_id": mongo_anterior["_id"]}, mongo_anterior, upsert=True)
        else:
          coleccion.delete_many({"mysql_id": mongo_nuevo["mysql_id"]})
      raise
    finally:
      connection.close()

    accion = "actualizado" if operacion_actualizacion else "creado"
    return True, f"Producto {accion} y sincronizado en MySQL y MongoDB."

  @staticmethod
  def eliminar_producto(producto_id):
    connection = get_mysql_connection()
    db = get_mongo_connection()
    coleccion = db.producto
    mongo_anterior = None

    try:
      with connection.cursor() as cursor:
        cursor.execute("SELECT * FROM producto WHERE idproducto = %s", (producto_id,))
        producto = cursor.fetchone()
        if not producto:
          connection.rollback()
          return False, "El producto no existe."

        filtro_mongo = {
          "$or": [
            {"mysql_id": producto_id},
            {"producto_id": producto_id},
            {"nombre_normalizado": _normalizar_texto(producto["producto"])}
          ]
        }
        mongo_anterior = list(coleccion.find(filtro_mongo))

        cursor.execute("DELETE FROM producto WHERE idproducto = %s", (producto_id,))
        coleccion.delete_many(filtro_mongo)
        connection.commit()
    except Exception:
      connection.rollback()
      if mongo_anterior:
        coleccion.insert_many(mongo_anterior)
      raise
    finally:
      connection.close()

    return True, "Producto eliminado de MySQL y MongoDB."