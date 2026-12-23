# inquisitor_build_info

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans `inquisitor_meta.prom` |
| Type | gauge |
| Labels | `version` |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Rien, et c'est voulu : la valeur est toujours 1, l'information est dans le label `version`. C'est la convention Prometheus pour exposer un attribut. Elle sert à l'inventaire du parc : savoir quelle version tourne où, vérifier qu'un déploiement est bien passé partout, et expliquer pourquoi un hôte n'émet pas une série que les autres émettent. Un changement de version fait apparaître une nouvelle série et disparaître l'ancienne, puisque le label change.

## Alerte associée

Aucune. L'inventaire se lit à la demande, avec la requête du guide d'alerting :

```promql
count by (version) (inquisitor_build_info)
```

Plus d'une ligne dans le résultat signifie que le parc n'est pas homogène.

## Trouver la source

```bash
inquisitor --version
dpkg-query -W inquisitor
grep inquisitor_build_info /var/lib/prometheus/node-exporter/inquisitor_meta.prom
```

La première commande donne la version du code réellement exécuté. La deuxième donne la version du paquet installé : un écart entre les deux signale une installation faite hors du paquet. Le `grep` montre la ligne publiée, donc ce que Prometheus voit ; si elle contredit `inquisitor --version`, c'est que le fichier n'a pas été réécrit depuis la mise à jour.

## Faux positif

Aucun faux positif connu. Juste après une mise à jour, le label porte encore l'ancienne version tant qu'aucun tier n'a réécrit `inquisitor_meta.prom` : attendez une activation du tier `fast`.
