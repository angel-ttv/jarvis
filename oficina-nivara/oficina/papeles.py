"""Los papeles base de Nivara: borradores para que los complete un abogado.

Revisados el 26/12/2026 contra la Ley Federal de Protección de Datos Personales
en Posesión de los Particulares (20/03/2025; arts. 7, 8, 15, 16, 28 y 31) y la
Ley Federal de Protección al Consumidor (arts. 56 y 76 Bis, con la reforma del
12/12/2025 sobre cobros recurrentes). {{campos}}: salen de data/empresa.json.
"""

AVISO = ("> BORRADOR. No lo publiques ni lo firmes hasta que lo revise un abogado y se llenen los [FALTA].\n\n")
PIE = "\n\nÚltima actualización: [FALTA: fecha en que se publique]\n"
QUIEN = "{{nombre}}, con domicilio en {{domicilio}} (en adelante, «Nivara»)"
CONTACTO = "{{correo}} o WhatsApp {{telefono}}"


def terminos(p):
    t = [f"# Términos y condiciones de {p.nombre}\n", AVISO,
         f"## 1. Quiénes somos\n{p.nombre} lo ofrece {QUIEN}. Contacto: {CONTACTO}. Al contratarlo o usarlo aceptas "
         "estos términos.",
         f"## 2. Qué es\n{p.que}. Lo que incluye tu contratación es lo que aparezca en la cotización, el plan o la "
         "página donde lo compras, antes de pagar."]
    if p.tipo == "suscripcion":
        t += ["## 3. Precio y cobros\n- Antes de contratar te mostramos el precio total con impuestos, cada cuándo se "
              "cobra y la fecha de cobro.\n- Solo hay cobro automático si lo autorizas de forma expresa.\n- Si tu plan se "
              "renueva solo, te avisamos al menos 5 días naturales antes de la renovación y puedes cancelar sin "
              "penalización.\n- Si el precio cambia, te avisamos antes y tú decides si sigues.",
              f"## 4. Prueba y cancelación\n- La prueba gratis, si la hay, dura lo que diga tu plan. No se cobra al "
              f"terminar sin tu autorización.\n- Puedes cancelar cuando quieras, de inmediato, escribiendo a {CONTACTO}. "
              "No se te vuelve a cobrar.\n- El periodo que ya pagaste: [FALTA: decidir si se usa hasta el final o se "
              "regresa la parte no usada].",
              "## 5. Tus datos\nLa información de tu negocio es tuya. Puedes pedir una copia antes o después de cancelar. "
              "La guardamos [FALTA: número de días] después de la cancelación y luego la borramos, salvo lo que la ley "
              "obligue a conservar.",
              "## 6. Tu parte\n- Cuida tus contraseñas y a quién le das acceso.\n- Revisa que tus precios, inventario y "
              "cuentas estén bien capturados.\n- No lo uses para nada ilegal ni lo revendas sin permiso por escrito.",
              "## 7. Fallas y soporte\nAtendemos por WhatsApp y correo en [FALTA: horario]. Puede haber pausas por "
              "mantenimiento, internet o servicios de terceros. Si una falla nuestra te deja sin servicio, "
              "[FALTA: compensación, por ejemplo días extra]."]
    elif p.tipo == "servicio":
        t += ["## 3. Precio y pago\n- La cotización por escrito dice el total con impuestos, qué incluye y la fecha de "
              "entrega.\n- Se paga 50% para empezar y 50% al entregar. Las mensualidades van por adelantado.\n- Dominio, "
              "anuncios y licencias de terceros se pagan aparte, salvo que la cotización diga que van incluidos.",
              "## 4. Entregas y cambios\n- La fecha cuenta desde que recibimos el anticipo y tu material completo.\n- "
              "Incluye [FALTA: número] rondas de cambios. Lo que no estaba en la cotización se cotiza aparte antes de hacerlo.",
              f"## 5. Cancelación\nVe la «Política de pagos, cancelaciones y devoluciones». Las mensualidades se cancelan "
              f"cuando quieras escribiendo a {CONTACTO}.",
              "## 6. De quién es el trabajo\nAl terminar de pagar, el diseño y los textos hechos para ti son tuyos. Las "
              "herramientas y partes de código que Nivara usa en varios proyectos siguen siendo de Nivara y te damos "
              "permiso de usarlas en lo que te entregamos.",
              "## 7. Tu material\nNos confirmas que tienes permiso de usar los logos, fotos y textos que nos das."]
    elif p.tipo == "tienda":
        t += ["## 3. Pedidos y pago\nAntes de confirmar ves el producto, sus medidas y material, el precio total con "
              "impuestos, el envío y la forma de pago. Te mandamos un comprobante de tu pedido.",
              "## 4. Envíos\nEntregamos en [FALTA: zonas] en [FALTA: días]. Si no podemos cumplir la fecha, te avisamos y "
              "puedes cancelar con devolución completa de lo que hayas pagado.",
              "## 5. Cambios y devoluciones\n- Puedes arrepentirte dentro de los 5 días hábiles siguientes a la entrega, si "
              "el producto está sin usar. Se te regresa el precio; el envío de regreso va por tu cuenta.\n- Si llegó "
              "dañado, equivocado o con defecto, el cambio o la devolución no te cuesta nada.\n- Productos hechos a tu "
              "gusto: [FALTA: que el abogado confirme cómo aplica la revocación].",
              "## 6. Existencias\nSi un producto se agota después de tu compra, te avisamos y tú escoges otro o tu dinero."]
    else:
        t += ["## 3. Tu cuenta y edad\nDa datos verdaderos y cuida tu acceso. Edad mínima: [FALTA: edad]. Los menores "
              "necesitan permiso de su mamá, papá o tutor.",
              "## 4. Qué no se permite\nSubir cosas ajenas sin permiso, acosar, amenazar, engañar, publicar datos de otras "
              "personas o hacer algo ilegal. Podemos quitar ese contenido o cerrar la cuenta, y te decimos el motivo.",
              "## 5. Tu contenido\nLo que subes es tuyo. Solo nos das permiso de guardarlo y mostrarlo para que el "
              "servicio funcione. Se acaba cuando lo borras.",
              f"## 6. Límites\n{p.no or 'El servicio puede tener errores.'} Las respuestas de una IA pueden estar "
              "equivocadas: revísalas antes de decidir algo importante.",
              "## 7. Pagos\nSi hay funciones de pago, verás el precio total antes de aceptar. No hay cobros automáticos sin "
              "tu autorización expresa y puedes cancelarlos de inmediato."]
    n = len(t) - 1
    t += [f"## {n}. Responsabilidad\nRespondemos por lo que ofrecemos y por nuestros errores. Nada de este documento te "
          "quita los derechos que te da la Ley Federal de Protección al Consumidor.",
          f"## {n + 1}. Quejas y ley\nEscríbenos a {CONTACTO} y te respondemos en [FALTA: días]. También puedes acudir a la "
          "Procuraduría Federal del Consumidor (Profeco). Aplican las leyes de México. Tribunales: [FALTA: ciudad].",
          f"## {n + 2}. Cambios\nSi cambiamos estos términos, publicamos la nueva versión con su fecha y te avisamos antes "
          "si te afecta."]
    return "\n\n".join(t) + PIE


def privacidad(p):
    return "\n\n".join([
        f"# Aviso de privacidad de {p.nombre}\n", AVISO,
        f"## Quién cuida tus datos\n{QUIEN} es responsable de tus datos personales en {p.nombre}.",
        f"## Qué datos usamos\n- De quien contrata o usa el servicio: {p.datos}.\n- De pago: los procesa la empresa de "
        "cobro; Nivara no guarda el número de tu tarjeta.\n- No pedimos datos sensibles (salud, religión, preferencia "
        "sexual y similares). Si algún día hicieran falta, te pediríamos permiso expreso y por escrito.",
        "## Para qué\n**Necesario para darte el servicio (no requiere otro permiso):** crear tu cuenta o pedido, "
        "entregarte lo que contrataste, cobrar, dar soporte y cumplir la ley.\n\n**Solo si nos das permiso:** mandarte "
        "promociones, pedir tu opinión y mostrar tu negocio como ejemplo de nuestro trabajo.\n\n"
        "( ) Acepto las finalidades opcionales   ( ) No las acepto\n\nDecir que no, no cambia tu servicio.",
        f"## Con quién se comparten\nNos ayudan a dar el servicio: {p.otros or '[FALTA: proveedores]'}. Algunos pueden "
        "guardar datos fuera de México. No vendemos tus datos. Solo los entregamos a una autoridad cuando la ley lo obliga."
        + ("\n\nCuando un negocio guarda aquí datos de sus propios clientes o empleados, ese negocio es el responsable de "
           "ellos y Nivara solo los trata por encargo suyo." if p.tipo == "suscripcion" else ""),
        f"## Cómo limitar su uso\nEscribe «No quiero promociones» a {CONTACTO}.",
        f"## Tus derechos (acceso, rectificación, cancelación y oposición)\nEscribe a {CONTACTO} con:\n1. Tu nombre y un "
        "medio para contestarte.\n2. Un documento que acredite tu identidad o la de tu representante.\n3. Qué datos son y "
        "qué quieres: verlos, corregirlos, borrarlos o que dejemos de usarlos. Si es corregir, el dato correcto y su "
        "comprobante.\n\nTe respondemos en máximo 20 días y, si procede, lo hacemos en los 15 días siguientes. Es gratis. "
        "También puedes retirar tu permiso por este medio. Si no quedas conforme, puedes acudir a la Secretaría "
        "Anticorrupción y Buen Gobierno.",
        "## Cookies\n[FALTA: confirmar si la página usa cookies o estadísticas. Si no usa, decirlo así.]",
        "## Cambios\nSi este aviso cambia, publicamos la nueva versión con su fecha en [FALTA: enlace] y te avisamos por "
        "el medio de contacto que nos diste.",
        f"---\n\n**Aviso corto, para poner junto al formulario:**\n\n{QUIEN} usa tus datos ({p.datos}) para darte el "
        "servicio, cobrar y dar soporte. Con tu permiso, también para mandarte promociones; puedes negarte aquí mismo o "
        f"escribiendo a {CONTACTO}. Aviso completo: [FALTA: enlace]."]) + PIE


def preguntas(p):
    return (f"# Preguntas frecuentes de {p.nombre}\n\n> Lo va mejorando Servicio al cliente. Lo que diga [FALTA] lo "
            "contesta Ángel.\n\n" + "\n\n".join(f"**{a}**\n{b}" for a, b in p.faq)
            + (f"\n\n**¿Puedo cancelar?**\nSí, cuando quieras, escribiendo a {CONTACTO}." if p.tipo == "suscripcion" else "")
            + f"\n\n**¿Con quién hablo si algo falla?**\nEscribe a {CONTACTO}.\n")


def del_proyecto(p):
    if not p.tipo:
        return []
    return [("Términos y condiciones", terminos(p)), ("Aviso de privacidad", privacidad(p)),
            ("Preguntas frecuentes", preguntas(p))]


def de_la_empresa():
    a = AVISO
    return [
        ("00 Qué falta para abrir Nivara", """# Qué falta para abrir Nivara

Márcalo conforme lo tengas. Los costos cambian: confírmalos en la página oficial el día que lo hagas.

## Primero
- [ ] Decidir cómo empezar: a tu nombre (persona física) o con una empresa. Pregúntale a un contador cuál te conviene.
- [ ] RFC activo con la actividad correcta y e.firma vigente (SAT).
- [ ] Definir el domicilio que irá en contratos y avisos. Llenarlo en data\\empresa.json.
- [ ] Cuenta de banco solo para el negocio.

## Si va a ser empresa
- [ ] Ver si te queda una SAS: se crea en línea, sin notario, y acepta un solo socio. Tiene un tope de ingresos al año.
- [ ] Autorización del nombre ante la Secretaría de Economía.

## Marca
- [ ] Buscar en el IMPI si «Nivara» está libre. Hay otros negocios con ese nombre: hazlo ANTES de gastar en publicidad.
- [ ] Decidir la clase (software y servicios van en clases distintas; se paga por cada una).
- [ ] Si no está libre, registrar un nombre que sí se pueda, por ejemplo con apellido.

## Antes del primer cobro
- [ ] Que un abogado revise los papeles de esta carpeta.
- [ ] Preguntarle si tu contrato debe registrarse en Profeco como contrato de adhesión.
- [ ] Poder facturar (CFDI) y saber qué impuestos cobrar.
- [ ] Publicar en la página el aviso de privacidad, los términos y las preguntas frecuentes.
- [ ] Escoger UNA lista de precios para el punto de venta: hoy hay dos ($149 al mes, y la de precios.md).
"""),
        ("01 Contrato de servicios", f"""# Contrato de prestación de servicios

{a}Entre {QUIEN}, y [FALTA: nombre del cliente], con domicilio en [FALTA: domicilio del cliente] («el Cliente»).

1. **Trabajo.** Nivara hará lo que describe la cotización [FALTA: número y fecha], que es parte de este contrato.
2. **Precio.** $[FALTA: total con impuestos]. 50% al firmar y 50% al entregar.
3. **Fechas.** Empieza al recibir el anticipo y el material completo. Entrega: [FALTA: fecha]. Si el Cliente tarda en dar material o respuestas, la fecha se mueve los mismos días.
4. **Revisión.** El Cliente tiene [FALTA: número] días hábiles para revisar y pedir correcciones de lo acordado. Incluye [FALTA: número] rondas.
5. **Cambios.** Lo que no esté en la cotización se cotiza por escrito y se hace solo si el Cliente lo acepta.
6. **Propiedad.** Al quedar pagado, lo hecho en exclusiva para el Cliente es suyo. Las herramientas y código reutilizable siguen siendo de Nivara, con permiso de uso sin fecha límite para el Cliente dentro de lo entregado.
7. **Material del Cliente.** El Cliente confirma que tiene derecho a usar lo que entrega.
8. **Datos personales y secreto.** Cada parte cuida la información de la otra. Si Nivara maneja datos de clientes del Cliente, lo hace solo siguiendo sus instrucciones y los devuelve o borra al terminar.
9. **Garantía.** Nivara corrige sin costo las fallas de lo entregado durante [FALTA: días; que el abogado confirme el mínimo legal].
10. **Terminación.** Cualquiera puede terminarlo por escrito. Se paga lo ya hecho y se devuelve la parte del anticipo que no se haya trabajado.
11. **Incumplimiento.** Quien incumpla tiene [FALTA: días] para corregir después de que se le avise por escrito.
12. **Ley.** Leyes de México. Tribunales de [FALTA: ciudad]. El Cliente conserva sus derechos ante Profeco cuando apliquen.

Lugar y fecha: ____________________

Nivara: ____________________    Cliente: ____________________
"""),
        ("02 Pagos, cancelaciones y devoluciones", f"""# Política de pagos, cancelaciones y devoluciones

{a}## Pagos
- Trabajos: 50% para empezar, 50% al entregar.
- Mensualidades: por adelantado. Antes de contratar decimos el monto, cada cuándo y qué día se cobra.
- Cobro automático: solo si lo autorizas de forma expresa.
- Renovación automática: te avisamos al menos 5 días naturales antes y puedes cancelar sin penalización.

## Cancelar una mensualidad
Escribe «Quiero cancelar» a {CONTACTO}. Se cancela en ese momento y te confirmamos por escrito. No hay penalización.

## Cancelar un trabajo
- Antes de empezar: se devuelve todo el anticipo.
- Ya empezado: te enseñamos lo avanzado, se cobra esa parte y se devuelve el resto.
- Si nosotros no cumplimos lo acordado y no lo corregimos: se devuelve lo pagado por lo que no se entregó.

## Arrepentimiento
La Ley Federal de Protección al Consumidor da 5 días hábiles para arrepentirse en las ventas que cubre su artículo 56. [FALTA: que el abogado confirme en cuáles de nuestros servicios aplica.]

## Cuándo llega tu dinero
En máximo [FALTA: días] hábiles, por el mismo medio con el que pagaste.
"""),
        ("03 Garantía y soporte", f"""# Garantía y soporte

{a}**Qué cubre:** errores de lo que entregamos y que funcione como se acordó.

**Qué no cubre:** equipo dañado, virus, cambios hechos por otra persona, falta de internet o fallas de servicios ajenos. Te ayudamos a encontrar la causa.

| Qué pasa | Ejemplo | Contestamos en |
|---|---|---|
| Urgente | No se puede cobrar | [FALTA: horas] |
| Normal | Un reporte sale mal | [FALTA: horas] |
| Duda | ¿Cómo agrego un producto? | [FALTA: horas] |

**Horario:** [FALTA: días y horas]. **Dónde:** {CONTACTO}.

**Al reportar manda:** qué hacías, qué salió y una foto de la pantalla. Nunca mandes tu contraseña.
"""),
        ("04 Confidencialidad", f"""# Convenio de confidencialidad

{a}Entre {QUIEN}, y [FALTA: nombre de la otra parte].

1. **Qué es confidencial:** ideas, código, precios internos, clientes, datos y todo lo que se comparta como privado.
2. **Qué no lo es:** lo que ya era público, lo que la otra parte ya sabía o lo que obtuvo legalmente por otro lado.
3. **Obligación:** usarlo solo para [FALTA: proyecto], no compartirlo y cuidarlo como propio.
4. **Autoridad:** si una autoridad lo pide, se avisa antes a la otra parte cuando la ley lo permita.
5. **Al terminar:** se devuelve o se borra.
6. **Duración:** [FALTA: años]. Los datos personales se protegen sin fecha límite.
7. **Si se incumple:** se pagan los daños que se comprueben.

Fecha: ______________   Firmas: ____________________    ____________________
"""),
        ("05 Colaboradores y derechos de autor", f"""# Contrato con colaboradores por proyecto

{a}Para diseñadores, programadores o vendedores que apoyan en un proyecto y trabajan por su cuenta.

> Ojo: si la persona tiene horario, jefe y sueldo fijo, la ley la puede considerar empleada aunque firme esto. Consúltalo antes.

Entre {QUIEN}, y [FALTA: nombre del colaborador].

1. **Trabajo:** [FALTA: qué entrega y cuándo].
2. **Pago:** $[FALTA] [FALTA: forma y fecha], contra comprobante fiscal. Si es comisión: [FALTA: porcentaje, sobre qué y cuándo se paga].
3. **Independencia:** usa sus herramientas y organiza su tiempo.
4. **Derechos:** al recibir su pago, cede a Nivara los derechos para usar, cambiar y vender lo que hizo en este proyecto. Conserva su reconocimiento como autor. [FALTA: que el abogado revise plazo y requisitos de la cesión.]
5. **Originalidad:** confirma que es trabajo suyo o que tiene permiso, y avisa si usó IA o material de terceros.
6. **Secreto:** aplica el convenio de confidencialidad.
7. **Accesos:** no comparte claves y los devuelve al terminar.

Fecha: ______________   Firmas: ____________________    ____________________
"""),
        ("06 Uso de inteligencia artificial", f"""# Cómo usa Nivara la inteligencia artificial

{a}- Usamos IA para investigar, escribir borradores, programar y apoyar en soporte.
- Una persona revisa lo que se entrega, se publica o se manda a un cliente.
- La IA se puede equivocar. Si ves un error, escríbenos y lo corregimos.
- Usamos IA propia y de otras empresas. No decimos que todo es propio.
- No metemos datos de tus clientes en una IA externa sin que lo sepas y lo autorices.
- La IA no cobra, no firma y no cambia tus precios sola: propone y tú apruebas.

Dudas: {CONTACTO}.
"""),
        ("07 Atención a clientes", f"""# Cómo atendemos a un cliente

1. **Contestar** en [FALTA: horas]. Aunque no haya solución, decir «ya lo vi».
2. **Entender:** qué hacía, qué pasó, desde cuándo, foto.
3. **Decir** qué sigue y cuándo. Si no se sabe, decirlo.
4. **Resolver** y confirmar con el cliente que ya quedó.
5. **Anotar** en la libreta del proyecto qué falló y cómo se arregló.

**Queja:** no discutir. «Tienes razón en molestarte. Esto pasó y esto voy a hacer.»

**Devolución o cancelación:** seguir la política tal cual. No poner trabas.

**Nunca:** pedir contraseñas, prometer fechas sin saber, inventar funciones ni compartir datos de otro cliente.

Contacto público: {CONTACTO}.
"""),
    ]
