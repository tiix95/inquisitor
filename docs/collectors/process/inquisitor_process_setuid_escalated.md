# inquisitor_process_setuid_escalated

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le champ `Uid` de `/proc/PID/status`. La valeur compte les processus d'UID effectif 0 dont l'UID réel diffère, c'est-à-dire une élévation de privilège en cours. La métrique ne porte pas le drapeau d'anomalie : `sudo` et tout binaire setuid légitime produisent exactement ce motif. Elle sert de contexte, pas de constat.

## Alerte associée

Aucune. La métrique n'a pas de règle dédiée et ne porte pas le drapeau d'anomalie, donc elle n'alimente pas `InquisitorAnomalyReported` : elle est purement contextuelle. Son usage est la corrélation, par exemple un pic au moment d'un autre constat :

```promql
inquisitor_process_setuid_escalated
```

## Trouver la source

```bash
grep inquisitor_process_setuid_escalated \
    /var/lib/prometheus/node-exporter/inquisitor_process.prom
grep Uid /proc/<pid>/status
```

Le fichier `.prom` donne la valeur du dernier run du tier `fast`. La lecture de `Uid` montre les UID réel et effectif d'un processus donné, dans cet ordre.

## Faux positif

Aucun faux positif connu : la métrique ne lève aucune anomalie, donc rien n'est à calmer.
