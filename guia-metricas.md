# Guía de métricas de Quan Surto?

Todo se ve en el panel de GoatCounter (trafico-alvsixi.goatcounter.com). Los eventos aparecen como "páginas" con estos nombres. Tus visitas no cuentan en los navegadores donde hayas abierto el enlace `#no-contar` o guardado tu clave.

## 1. Cuánta gente entra
- Visitas y visitantes únicos por día: panel principal (GoatCounter cuenta una visita por persona cada 8 horas aprox.).
- Por zona: `/zona/cerdanya`, `/zona/sitges`... (demanda real de cada destino).
- Desde dónde llegan, país, móvil u ordenador, sistema (iPhone/Android): paneles de GoatCounter.

## 2. Cuánta gente repite (la más importante)
Cada dispositivo envía **una sola vez** cada número. Por eso se pueden dividir:
- `/dia/01`, `/dia/02`... `/dia/11+`: número de días distintos en que ha usado la app.
- **% que vuelve otro día = `/dia/02` ÷ `/dia/01`.**
- **% que llega a la tercera vez = `/dia/03` ÷ `/dia/01`.** Una curva que se estabiliza indica hábito.
- `/sesion/NN`: igual, pero contando visitas separadas por 30 minutos.
- `/regreso/1-dia`, `2-3-dias`, `4-7-dias`, `8-14-dias`, `mas-de-14-dias`: cuánto tardan en volver. En tu caso, "2-3 días" (viernes a domingo) y "4-7 días" (semanal) son la señal buena.

## 3. Instalación y acceso directo
- `/instalar/clic`: pulsan "Añadir al móvil".
- `/instalar/aceptada` y `/instalar/rechazada`: respuesta al aviso (Android/Chrome).
- `/instalar/instalada`: instalación confirmada (solo Android/Chrome).
- `/instalar/primer-uso-app`: primera vez que alguien abre la app desde el icono. **Es la mejor aproximación a "personas que la han instalado"**, también en iPhone.
- `/modo/app` frente a `/modo/web`: cuántas visitas llegan por el icono y cuántas por el navegador.

## 4. Boca a boca
- `/compartir/intento`: pulsan el botón.
- `/compartir/completado`: terminan el menú de compartir. No garantiza que el mensaje llegue.
- `/compartir/cancelado`: lo cierran.
- `/compartir/whatsapp-web`: compartir desde ordenador.
- `/compartido/entrada`: **alguien entra desde un enlace compartido**. Dividido entre `completado`, da cuántas personas nuevas trae cada compartición.

## 5. Valor y calidad
- `/util/si` y `/util/no`: "¿Te ha servido esta información?" (una vez al día por dispositivo).
- `/interaccion`: visita en la que la persona toca algo. Visitas sin interacción ÷ visitas totales = rebote.
- `/accion/subida`, `/accion/bajada`, `/accion/comparar`, `/accion/cambio-dia`, `/accion/calendario`: qué funciones se usan.
- `/vacio/<zona>`: veces que alguien ve una zona sin datos (dónde decepciona la app).
- `/error/datos`: la app no pudo cargar los datos.
- `/opinion/formulario`: abren el formulario de opinión.

## Cifras que yo vigilaría cada semana
1. Visitantes únicos (viernes y domingo por la tarde son tu hora clave).
2. % que vuelve otro día (`/dia/02` ÷ `/dia/01`).
3. `/util/si` ÷ (`/util/si` + `/util/no`).
4. `/compartido/entrada` ÷ `/compartir/completado`.
5. `/instalar/primer-uso-app` ÷ visitantes.
6. Consultas a Google del mes ÷ visitantes activos (el coste de servir a cada persona).

## Limitaciones
- El contador de visitas vive en el dispositivo: si alguien borra datos, cambia de móvil o usa otro navegador, cuenta como nueva. En Safari de iPhone el navegador borra estos datos tras unos días sin uso; la app instalada no.
- Con pocos usuarios, los porcentajes bailan mucho. Hacen falta decenas de personas para fiarse.
- Los eventos de GoatCounter se cuentan una vez por visita; si alguien pulsa el mismo botón 5 veces seguidas, sale 1.
