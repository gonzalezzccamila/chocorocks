/* Gramos de chocolate negro (Callebaut) que lleva cada opción de la web.
   Salen de las recetas de la hoja Tortas, escaladas al tamaño de cada opción igual que el costo
   (gramos de la receta × costo de la opción ÷ costo de la receta), redondeados a 10 g.
   Calculado el 13/12/2026. Solo productos donde el chocolate es protagonista y la marca está confirmada
   (Camila 13/12: el chocolate negro es siempre Callebaut; el blanco y el cacao en polvo no se nombran).
   Las opciones que se suman (rellenos de ganache) cuentan una vez por capa elegida. */
window.CHOCOLATE_GRAMOS = {
  "torta-golosa-26": 1180, "torta-golosa-22": 700,
  "mousse-de-chocolate-26": 540, "mousse-de-chocolate-22": 320,
  "cheesecake-de-chocolate-26": 640, "cheesecake-de-chocolate-22": 380,
  "marquise-26": 350, "marquise-22": 210,
  "vascamisu-26": 210, "vascamisu-22": 130,
  "brownie-26-*": 250, "brownie-22-*": 150,
  "bizcochuelo-ganache": 250, "bizcochuelo-22-ganache": 150,
  "bizcochuelo-relleno-ganache": 200, "bizcochuelo-22-relleno-ganache": 120,
};
