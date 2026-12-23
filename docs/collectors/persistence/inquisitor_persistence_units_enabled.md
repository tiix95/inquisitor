# inquisitor_persistence_units_enabled

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune règle dédiée |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de fichiers d'unité systemd dans l'état `enabled` sur cet hôte, lu
par `systemctl list-unit-files --state=enabled`. C'est un inventaire, jamais
un constat : aucune valeur n'est anormale en soi. Elle sert de dénominateur
et de contexte quand `units_unexpected` monte, et son effondrement signale un
hôte qui a perdu des services. Un `systemctl enable` est la persistance la
plus propre et la plus durable qui soit, donc ce compte mérite d'être suivi.

## Alerte associée

Aucune règle ne cible cette série, et elle ne porte pas le drapeau
d'anomalie : elle est purement contextuelle. Le constat correspondant est
porté par [`inquisitor_persistence_units_unexpected`](inquisitor_persistence_units_unexpected.md).

## Trouver la source

```bash
systemctl list-unit-files --state=enabled --no-legend --no-pager --plain
grep inquisitor_persistence_units_enabled \
    /var/lib/prometheus/node-exporter/inquisitor_persistence.prom
inquisitor --verbose show --collector persistence
```

La première commande est exactement la lecture faite par l'agent : son nombre
de lignes est la valeur attendue. Le `.prom` donne la valeur réellement
publiée et sa date d'écriture. `show` rejoue le collecteur sans écrire de
fichier.

## Faux positif

Aucun faux positif connu : la série n'expose qu'un inventaire brut.
