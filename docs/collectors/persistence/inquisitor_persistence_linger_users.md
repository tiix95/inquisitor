# inquisitor_persistence_linger_users

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `linger_dir` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre de fichiers du répertoire de linger, `/var/lib/systemd/linger` par
défaut : un fichier par compte autorisé à garder ses unités utilisateur en
vie sans session ouverte. La série est émise à chaque run, baseline ou pas.
Elle n'est pas marquée comme anomalie, mais c'est une valeur à surveiller :
le linger est ce qui transforme une unité utilisateur en persistance durable,
qui survit à la déconnexion et au redémarrage.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Un marqueur de linger ajouté est
compté comme constat par
[`inquisitor_persistence_user_units_unexpected`](inquisitor_persistence_user_units_unexpected.md).

## Trouver la source

```bash
ls -l /var/lib/systemd/linger/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
grep inquisitor_persistence_linger_users \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
```

Le `ls` donne les fichiers exactement comptés par la métrique : chaque nom de
fichier est un nom de compte. La baseline, clé `user_units`, liste les
marqueurs de référence sous la forme `linger:<nom>`. Le `.prom` donne la
valeur publiée et sa date d'écriture.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut. Un linger
légitime reste compté, c'est voulu.
