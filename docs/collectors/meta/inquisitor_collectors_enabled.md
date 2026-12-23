# inquisitor_collectors_enabled

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans `inquisitor_meta.prom` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le nombre de collecteurs activés sur cet hôte, calculé à partir du registre et de la configuration lue, et non des collecteurs sélectionnés pour le run en cours : les trois tiers réécrivent le même fichier, donc un compte par run les ferait se contredire chaque minute. C'est la métrique qui explique une série manquante. Un collecteur désactivé voit son `.prom` supprimé, donc ses séries disparaissent au lieu de passer à zéro, et rien d'autre ne signale que la surveillance a été réduite.

## Alerte associée

Aucune. Désactiver un collecteur est une décision d'administration légitime, donc aucun seuil générique n'a de sens. Surveillez plutôt l'écart avec `inquisitor_collectors_registered` :

```promql
inquisitor_collectors_registered - inquisitor_collectors_enabled
```

## Trouver la source

```bash
grep inquisitor_collectors_enabled /var/lib/prometheus/node-exporter/inquisitor_meta.prom
inquisitor list
grep -r -E 'disabled_collectors|enabled' /etc/inquisitor/
```

Le `grep` sur le fichier donne la valeur publiée. `inquisitor list` énumère les collecteurs intégrés, donc ce qui pourrait tourner. La dernière commande montre ce qui a été désactivé : `disabled_collectors` dans la section `[main]`, ou `enabled` dans la section d'un collecteur. La configuration lue est `/etc/inquisitor/inquisitor.conf`, puis les fragments `/etc/inquisitor/conf.d/*.conf` dans l'ordre alphabétique.

## Faux positif

Aucun faux positif connu. Une baisse de la valeur est toujours le reflet d'un changement de configuration, qui prend effet dès l'invocation suivante, sans redémarrage de service.
