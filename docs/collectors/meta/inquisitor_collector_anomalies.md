# inquisitor_collector_anomalies

| | |
|---|---|
| Origine | [runner](README.md) (meta), écrite dans le `.prom` du collecteur |
| Type | gauge |
| Labels | `collector`, `tier` |
| Anomalie | non |
| Alerte | `InquisitorAnomalyReported` |
| Option | aucune |

## Ce qu'elle mesure

La somme des valeurs de toutes les métriques marquées « anomalie » par ce collecteur sur son dernier run. C'est le filet de sécurité de l'alerting : tout constat porté par une métrique d'anomalie y est compté, y compris celui d'un collecteur ajouté plus tard pour lequel personne n'a encore écrit de règle dédiée. Elle dit qu'il s'est passé quelque chose et sur quel collecteur, jamais quoi : le détail, lui, n'existe que dans le journal du tier.

## Alerte associée

`InquisitorAnomalyReported`, sévérité `info`, avec une clause `for: 30m` :

```promql
inquisitor_collector_anomalies > 0
```

La sévérité `info` est volontaire : chaque constat sérieux possède déjà sa règle dédiée, avec la bonne sévérité et le bon délai. Monter celle-ci les doublerait toutes. Un counter ne peut jamais entrer dans cette somme, donc les deux séries `inquisitor_fail2ban_jail_*_total` en sont absentes par construction.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h
inquisitor --verbose show --collector kernel
grep inquisitor_collector_anomalies /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

Le journal nomme les constats, à raison de 20 entrées nommées au maximum par constat : c'est la seule source des noms de fichiers, de ports ou de modules. Rejouer le collecteur montre si l'anomalie est encore présente. Le `.prom` du collecteur contient à la fois la somme et les métriques qui l'alimentent, donc il désigne laquelle a compté.

## Faux positif

Aucun faux positif propre à cette série : elle ne fait qu'additionner. Un faux positif vient toujours de l'une des métriques sommées, et se règle sur l'option du collecteur concerné, pas sur le seuil de la règle.
