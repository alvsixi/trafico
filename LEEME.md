# Tiempo de viaje (subida y bajada)

Mide cada 15 min, con GitHub Actions, cuánto se tarda entre dos sitios, y lo dibuja en una página que se abre desde el móvil.

## Puesta en marcha (una sola vez)

1. En github.com crea un repositorio **público** (por ejemplo `trafico`). Tiene que ser público para que GitHub Pages sea gratis.
2. Sube todo el contenido de esta carpeta, incluida la carpeta oculta `.github`. Si no puedes subirla arrastrando, crea el archivo con “Add file → Create new file” y escribe `.github/workflows/medir.yml` como nombre.
3. En Settings → Secrets and variables → Actions, crea un secreto llamado `GOOGLE_MAPS_API_KEY` con tu clave de Google (Routes API).
4. En Settings → Pages, elige “Deploy from a branch”, rama `main`, carpeta `/ (root)`. La dirección será `https://TU_USUARIO.github.io/trafico/`.
5. Prueba: pestaña Actions → “Medir trayecto” → Run workflow, marca “Medir ahora aunque no toque”. Si sale en verde, aparecerá una fila en `data.csv`.
6. Abre la dirección de la página en el móvil y compártela con tu mujer.

## Cambiar origen, destino y días

En la página, abre “Ajustes”. Para guardar desde ahí necesitas una clave de GitHub (Settings → Developer settings → Fine-grained tokens), limitada a este repositorio con permiso “Contents: Read and write”. Se queda guardada solo en tu móvil. También puedes editar `config.json` directamente en GitHub.

## Ojo

- El repositorio es público: cualquiera puede ver `config.json`. Usa nombres de población (“Barcelona”, “Puigcerdà”), no tu dirección exacta. La clave de Google va en el secreto y no se ve.
- Restringe la clave de Google a Routes API y pon una alerta de presupuesto.
- Cada 15 minutos entre las 14:00 y las 24:00 son 40 consultas por día medido.
- Las horas programadas de GitHub pueden retrasarse unos minutos. Es normal.
