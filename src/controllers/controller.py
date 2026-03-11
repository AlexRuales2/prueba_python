from flask import Blueprint, flash, redirect, render_template, request, url_for

from src.models.model_categorias import Categoria
from src.models.model_productos import Producto


productos_c = Blueprint(
  "productos_c", __name__, template_folder="../templates"
)


@productos_c.route("/")
def inicio():
  resumen = {
    "categorias": len(Categoria.listar_categorias()),
    "productos_mysql": len(Producto.listar_productos()),
    "productos_mongo": len(Producto.listar_productos_mongo()),
  }
  return render_template("dashboard.html", resumen=resumen)


@productos_c.route("/categorias")
def ver_categorias():
  categoria_id = request.args.get("editar", type=int)
  categoria_editar = Categoria.obtener_categoria(categoria_id) if categoria_id else None
  return render_template(
    "categorias.html",
    categorias=Categoria.listar_categorias(),
    categoria_editar=categoria_editar,
  )


@productos_c.route("/categorias/guardar", methods=["POST"])
def guardar_categoria():
  categoria_id = request.form.get("idcategoria", type=int)
  nombre = request.form.get("categoria", "")
  exito, mensaje = Categoria.guardar_categoria(nombre, categoria_id)
  flash(mensaje, "success" if exito else "danger")
  return redirect(url_for("productos_c.ver_categorias"))


@productos_c.route("/categorias/<int:categoria_id>/eliminar", methods=["POST"])
def eliminar_categoria(categoria_id):
  exito, mensaje = Categoria.eliminar_categoria(categoria_id)
  flash(mensaje, "success" if exito else "danger")
  return redirect(url_for("productos_c.ver_categorias"))


@productos_c.route("/productos")
def ver_productos():
  producto_id = request.args.get("editar", type=int)
  producto_editar = Producto.obtener_producto(producto_id) if producto_id else None
  return render_template(
    "productos.html",
    productos=Producto.listar_productos(),
    categorias=Categoria.listar_categorias(),
    producto_editar=producto_editar,
  )


@productos_c.route("/productos/guardar", methods=["POST"])
def guardar_producto():
  producto_id = request.form.get("idproducto", type=int)
  nombre = request.form.get("producto", "")
  marca = request.form.get("marca", "")
  precio = request.form.get("precio", "")
  categoria_id = request.form.get("idcategoria", type=int)
  imagen_url = request.form.get("imagen_url", "")
  descripcion = request.form.get("descripcion", "")

  exito, mensaje = Producto.guardar_producto(
    nombre=nombre,
    marca=marca,
    precio=precio,
    categoria_id=categoria_id,
    producto_id=producto_id,
    imagen_url=imagen_url,
    descripcion=descripcion,
  )
  flash(mensaje, "success" if exito else "danger")
  return redirect(url_for("productos_c.ver_productos"))


@productos_c.route("/productos/<int:producto_id>/eliminar", methods=["POST"])
def eliminar_producto(producto_id):
  exito, mensaje = Producto.eliminar_producto(producto_id)
  flash(mensaje, "success" if exito else "danger")
  return redirect(url_for("productos_c.ver_productos"))


@productos_c.route("/relaciones")
def ver_relaciones():
  return render_template("relaciones.html", productos=Producto.listar_productos())


@productos_c.route("/mongo/productos")
@productos_c.route("/imagenes_productos")
def ver_productos_mongo():
  return render_template(
    "mongo_productos.html",
    productos_mongo=Producto.listar_productos_mongo(),
    categorias=Categoria.listar_categorias(),
  )