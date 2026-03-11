import pymysql


MYSQL_SETTINGS = {
  "host": "localhost",
  "user": "root",
  "password": "",
  "charset": "utf8mb4",
  "cursorclass": pymysql.cursors.DictCursor,
}


def get_mysql_connection(database="mercancia"):
  settings = MYSQL_SETTINGS.copy()
  if database:
    settings["database"] = database
  return pymysql.connect(**settings)


def get_table_columns(table_name):
  connection = get_mysql_connection()
  try:
    with connection.cursor() as cursor:
      cursor.execute(f"SHOW COLUMNS FROM {table_name}")
      return {column["Field"] for column in cursor.fetchall()}
  finally:
    connection.close()


def get_producto_brand_column():
  columns = get_table_columns("producto")
  if "marca" in columns:
    return "marca"
  if "marcar" in columns:
    return "marcar"
  return "marca"


def initialize_mysql_database():
  connection = get_mysql_connection(database=None)
  try:
    with connection.cursor() as cursor:
      cursor.execute(
        "CREATE DATABASE IF NOT EXISTS mercancia "
        "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
      )
      cursor.execute("USE mercancia")
      cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS categoria (
          idcategoria INT AUTO_INCREMENT PRIMARY KEY,
          categoria VARCHAR(120) NOT NULL UNIQUE
        ) ENGINE=InnoDB
        """
      )
      cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS producto (
          idproducto INT AUTO_INCREMENT PRIMARY KEY,
          producto VARCHAR(150) NOT NULL UNIQUE,
          marca VARCHAR(120) NOT NULL,
          precio DECIMAL(10, 2) NOT NULL,
          idcategoria INT NOT NULL,
          imagen_url VARCHAR(500),
          fecha_subida TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
          CONSTRAINT fk_producto_categoria
            FOREIGN KEY (idcategoria) REFERENCES categoria(idcategoria)
            ON UPDATE CASCADE
            ON DELETE RESTRICT
        ) ENGINE=InnoDB
        """
      )
      cursor.execute("ALTER TABLE producto ADD COLUMN IF NOT EXISTS imagen_url VARCHAR(500)")
      cursor.execute("ALTER TABLE producto ADD COLUMN IF NOT EXISTS fecha_subida TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")
    connection.commit()
  finally:
    connection.close()