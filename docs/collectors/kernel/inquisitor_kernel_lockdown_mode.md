# inquisitor_kernel_lockdown_mode

| | |
|---|---|
| Collecteur | [`kernel`](README.md), tier `fast` |
| Type | gauge |
| Labels | `mode` (`none`, `integrity`, `confidentiality`) |
| Anomalie | non |
| Alerte | aucune |
| Option | aucune |

## Ce qu'elle mesure

Le mode de lockdown noyau actif. L'agent lit `/sys/kernel/security/lockdown`, dont le mode actif est le jeton entre crochets, et émet les trois séries : celle du mode actif vaut 1, les deux autres 0. Le lockdown est ce qui empêche un root d'écrire dans la mémoire du noyau ; `mode="none"` à 1 signifie que la frontière root/noyau n'existe pas. Les séries ne sont émises que si le fichier existe.

## Alerte associée

Aucune règle dédiée, et la série ne porte pas le drapeau d'anomalie : elle n'est pas couverte par le filet `InquisitorAnomalyReported`. Elle est purement contextuelle, à corréler avec les constats de modules et de kprobes.

## Trouver la source

```bash
cat /sys/kernel/security/lockdown
grep inquisitor_kernel_lockdown_mode /var/lib/prometheus/node-exporter/inquisitor_kernel.prom
```

La première commande donne les trois modes, le mode actif étant entre crochets. La seconde montre le décodage retenu par l'agent au dernier run.

## Faux positif

Aucun faux positif connu. Le mode ne change qu'au boot, par la ligne de commande du noyau, ou par un passage à un mode plus strict en cours de vie.
