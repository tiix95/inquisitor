# inquisitor_logs_kernel_oom_recent

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de messages noyau, sur la fenêtre glissante, contenant `out of memory`, `oom-killer`, `oom_reaper` ou `oom killer`. Le collecteur lit `journalctl -k --since=-<event_window> --no-pager -o cat` et compte les lignes correspondantes.

Une valeur non nulle dit que le noyau a tué des processus faute de mémoire. L'intérêt pour la sécurité est indirect : un OOM-killer qui s'en prend aux services de journalisation ou à auditd fait taire la collecte de preuves sans que personne n'ait eu à les arrêter.

Le label `window` reprend la valeur de `event_window`, `1h` par défaut. Changer cette option change la valeur du label, donc casse toute requête qui filtre dessus.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. La supervision de la mémoire relève de `node_exporter` ; ici, la série sert à expliquer pourquoi un service de journalisation s'est arrêté.

## Trouver la source

```bash
journalctl -k --since=-1h --no-pager | grep -iE 'out of memory|oom'
systemctl is-active systemd-journald rsyslog auditd
journalctl -u inquisitor@slow.service --since -1h
```

La première commande refait la lecture de l'agent et nomme les processus tués. La deuxième dit si un service de journalisation fait partie des victimes. Le journal du tier `slow` confirme le passage du collecteur. Remplacez `1h` par la valeur de `event_window` si vous l'avez changée.

## Faux positif

Aucun faux positif connu. Un hôte volontairement surchargé produit des OOM légitimes, sans aucun rapport avec une intrusion.
