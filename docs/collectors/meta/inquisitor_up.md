# inquisitor_up

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans `inquisitor_meta.prom` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Vaut 1 quand l'agent a terminé un run. Elle ne vaut jamais 0 : le fichier `inquisitor_meta.prom` n'est écrit qu'à la fin d'une invocation réussie. Sa seule information utile est donc sa présence, et surtout la fraîcheur du fichier qui la porte. Ne la confondez pas avec le `up` de Prometheus, qui concerne le scrape de `node_exporter` : ici, `node_exporter` peut répondre parfaitement alors qu'Inquisitor est arrêté depuis des jours. Pour savoir si l'agent tourne encore, c'est `inquisitor_collector_last_run_timestamp_seconds` qu'il faut lire.

## Alerte associée

Aucune. Une règle sur `inquisitor_up == 0` ne se déclencherait jamais, puisque la valeur 0 n'est pas émise. La péremption est couverte par les trois règles de fraîcheur du tier, dans le groupe `inquisitor-health`.

## Trouver la source

```bash
ls -l /var/lib/prometheus/node-exporter/inquisitor_meta.prom
grep inquisitor_up /var/lib/prometheus/node-exporter/inquisitor_meta.prom
systemctl list-timers 'inquisitor-*'
```

La date du fichier `inquisitor_meta.prom` est la seule chose à regarder : les trois tiers le réécrivent, donc elle date de la dernière invocation, quel qu'en soit le tier. Le `grep` confirme que la ligne est bien publiée. Les timers disent pourquoi plus rien ne réécrit le fichier.

## Faux positif

Aucun faux positif connu. Le piège n'est pas un faux positif mais un faux négatif : la série reste à 1 pour toujours quand l'agent s'arrête, puisque plus personne n'écrase le fichier.
