# inquisitor_process_exe_unexpected_path

| | |
|---|---|
| Collecteur | [`process`](README.md), tier `fast` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | aucune règle dédiée, filet `InquisitorAnomalyReported` (info, for 30m) |
| Option | `allowed_exe_prefixes` |

## Ce qu'elle mesure

Le chemin de l'exécutable de chaque processus, comparé aux préfixes de `allowed_exe_prefixes`. Le contrôle n'a lieu que si le binaire n'est ni en mémoire, ni dans un répertoire temporaire. La valeur compte les processus dont l'exécutable vit ailleurs. Un binaire légitime vient de l'arborescence empaquetée ; ailleurs, personne ne l'a installé.

## Alerte associée

Aucune règle ne cible cette métrique. Elle porte le drapeau d'anomalie, donc elle alimente `inquisitor_collector_anomalies{collector="process"}` et déclenche le filet `InquisitorAnomalyReported`, severity `info` :

```promql
inquisitor_collector_anomalies > 0
```

Le `for: 30m` laisse passer un processus éphémère sans notifier.

## Trouver la source

```bash
journalctl -u inquisitor@fast.service --since -1h | grep "outside the allowed prefixes"
ls -l /proc/<pid>/exe
```

Le journal du tier `fast` donne le PID, le `comm` et le chemin exact du binaire incriminé : c'est ce chemin qui dit s'il faut élargir la configuration ou enquêter. La lecture du lien confirme la cible encore en vol.

## Faux positif

Une application installée hors gestionnaire de paquets (`/data`, `/app`, un venv Python, un binaire Go déployé à la main) est comptée à chaque run. Ajoutez son préfixe à `allowed_exe_prefixes`.
