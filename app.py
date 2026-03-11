from flask import Flask

from src.config.mysql_connection import initialize_mysql_database
from src.controllers.controller import productos_c


app = Flask(__name__, template_folder="src/templates")
app.config["SECRET_KEY"] = "crud-sincronizado-mercancia"

initialize_mysql_database()
app.register_blueprint(productos_c)


if __name__ == "__main__":
  app.run(debug=True)