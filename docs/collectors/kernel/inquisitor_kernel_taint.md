# inquisitor_kernel_taint

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

La valeur brute de `/proc/sys/kernel/tainted`, un masque de bits. Le noyau y enregistre définitivement tout ce qu'il a accepté d'anormal depuis le boot : la valeur ne redescend jamais, elle ne peut que croître jusqu'au prochain redémarrage. Le décodage bit par bit est dans `inquisitor_kernel_taint_bit`, et les trois bits qui comptent vraiment pour la sécurité dans `inquisitor_kernel_taint_dangerous`. Une hausse en cours de vie de l'hôte veut dire que quelque chose vient d'être accepté par le noyau.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, et sert à dater un changement dans l'historique Prometheus.

## Trouver la source

```bash
cat /proc/sys/kernel/tainted
journalctl -u inquisitor@fast.service --since -1h | grep "taint"
```

La première commande donne le masque courant. La seconde remonte les bits dangereux signalés par l'agent, ainsi que le cas où la valeur de taint est devenue illisible.

## Faux positif

Aucun faux positif connu : la métrique recopie une valeur du noyau sans la juger.
