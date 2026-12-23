# inquisitor_persistence_user_units_total

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | `user_unit_dirs`, `linger_dir` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées de la famille « unités utilisateur » : les fichiers
réguliers des répertoires de `user_unit_dirs`, suivis sous la forme
`chemin:empreinte`, plus les marqueurs de linger de `linger_dir`, suivis sous
la forme `linger:<nom>`. Par défaut les répertoires sont
`/home/*/.config/systemd/user` et `/root/.config/systemd/user`. C'est un
inventaire : une unité utilisateur échappe à l'inventaire système et tourne
avec les droits du compte, d'où l'intérêt de la compter à part.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat est porté par
[`inquisitor_persistence_user_units_unexpected`](inquisitor_persistence_user_units_unexpected.md).

## Trouver la source

```bash
find /home/*/.config/systemd/user /root/.config/systemd/user -type f
ls -l /var/lib/systemd/linger/
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Les deux premières commandes reproduisent les lectures de l'agent : la somme
de leurs fichiers est la valeur attendue. La baseline, clé `user_units`,
liste les entrées de référence, marqueurs `linger:` compris.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
