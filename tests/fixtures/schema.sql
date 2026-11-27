CREATE TABLE quipus(codigo_qu TEXT PRIMARY KEY, ordinal INTEGER UNIQUE NOT NULL,
 codigos_kh TEXT NOT NULL, alias TEXT, museo TEXT, procedencia TEXT,
 disponibilidad_origen TEXT NOT NULL, cuerdas_colgantes INTEGER NOT NULL);
CREATE TABLE fuentes_quipu(fuente_uid TEXT PRIMARY KEY,fuente TEXT NOT NULL,
 codigo_kh TEXT NOT NULL,khipu_id_fuente INTEGER NOT NULL,alias_fuente TEXT);
CREATE TABLE unidad_fuente(codigo_qu TEXT REFERENCES quipus(codigo_qu),
 fuente_uid TEXT REFERENCES fuentes_quipu(fuente_uid),codigo_kh TEXT,etiqueta TEXT);
CREATE TABLE cuerdas(cuerda_uid TEXT PRIMARY KEY,codigo_qu TEXT NOT NULL REFERENCES quipus(codigo_qu),
 fuente_uid TEXT NOT NULL REFERENCES fuentes_quipu(fuente_uid),cord_id_fuente INTEGER NOT NULL,
 posicion INTEGER,numero_investigador INTEGER,posicion_cm REAL,longitud_cm REAL,
 nivel INTEGER NOT NULL CHECK(nivel=1),grupo_uid TEXT,grupo_ordinal INTEGER,grupo_inicio_cm REAL,
 color TEXT,estado_color TEXT NOT NULL,valor INTEGER,valor_parcial INTEGER,
 estado_valor TEXT NOT NULL,n_nudos INTEGER NOT NULL,n_nudos_fuente INTEGER NOT NULL,
 n_registros_color INTEGER NOT NULL,n_registros_color_fuente INTEGER NOT NULL,conexion_estado TEXT NOT NULL,
 grupo_particion TEXT NOT NULL,incidencias_json TEXT NOT NULL);
CREATE TABLE grupos_nudos(grupo_nudos_uid TEXT PRIMARY KEY,
 cuerda_uid TEXT NOT NULL REFERENCES cuerdas(cuerda_uid),inicio_cm REAL,fin_cm REAL,n_nudos_fuente INTEGER);
CREATE TABLE nudos(nudo_uid TEXT PRIMARY KEY,cuerda_uid TEXT NOT NULL REFERENCES cuerdas(cuerda_uid),
 grupo_nudos_uid TEXT REFERENCES grupos_nudos(grupo_nudos_uid),tipo TEXT,valor_fuente INTEGER,
 vueltas REAL,ordinal INTEGER);
CREATE TABLE colores(color_uid TEXT PRIMARY KEY,cuerda_uid TEXT NOT NULL REFERENCES cuerdas(cuerda_uid),
 codigo TEXT,inicio_cm REAL,fin_cm REAL,componentes_json TEXT);
CREATE TABLE catalogo_colores(codigo TEXT PRIMARY KEY,descripcion TEXT,r REAL,g REAL,b REAL);
CREATE TABLE metadatos(clave TEXT PRIMARY KEY,valor TEXT NOT NULL);
CREATE TABLE diccionario(tabla TEXT,campo TEXT,descripcion TEXT,PRIMARY KEY(tabla,campo));
CREATE TABLE consultas_ejemplo(titulo TEXT PRIMARY KEY,consulta_sql TEXT NOT NULL);
CREATE INDEX cuerdas_qu ON cuerdas(codigo_qu,posicion);
CREATE INDEX cuerdas_khipu ON cuerdas(fuente_uid,posicion);
CREATE INDEX nudos_cuerda ON nudos(cuerda_uid);
CREATE INDEX colores_cuerda ON colores(cuerda_uid);
CREATE VIEW reto_color_valor_posicion AS
 SELECT c.codigo_qu,f.codigo_kh,q.alias,c.cuerda_uid,c.posicion,c.posicion_cm,
 c.color,c.valor,c.estado_color,c.estado_valor,c.n_nudos,c.n_nudos_fuente,
 c.n_registros_color,c.n_registros_color_fuente,c.numero_investigador,c.grupo_uid,c.grupo_ordinal,c.grupo_inicio_cm,
 c.longitud_cm,c.conexion_estado,c.grupo_particion,c.incidencias_json,
 f.fuente,c.cord_id_fuente,c.nivel
 FROM cuerdas c JOIN fuentes_quipu f ON f.fuente_uid=c.fuente_uid
 JOIN quipus q ON q.codigo_qu=c.codigo_qu;
