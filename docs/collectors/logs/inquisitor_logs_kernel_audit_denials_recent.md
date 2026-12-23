# inquisitor_logs_kernel_audit_denials_recent

| | |
|---|---|
| Collecteur | [`logs`](README.md), tier `slow` |
| Type | gauge |
| Labels | `window` |
| Anomalie | non |
| Alerte | aucune |
| Option | `event_window` |

## Ce qu'elle mesure

Nombre de messages noyau, sur la fenêtre glissante, contenant `apparmor="denied"`, `avc: denied` ou `avc:  denied`. Le collecteur lit `journalctl -k --since=-<event_window> --no-pager -o cat` et compte les lignes correspondantes.

Ce sont les refus prononcés par AppArmor ou SELinux. Un refus est d'abord une bonne nouvelle : le confinement a fonctionné. Il devient intéressant quand il se répète sur un service qui n'a aucune raison de sortir de son profil, ce qui est le comportement d'un processus détourné.

Le label `window` reprend la valeur de `event_window`, `1h` par défaut. Changer cette option change la valeur du label, donc casse toute requête qui filtre dessus.

## Alerte associée

Aucune règle dédiée et aucun drapeau d'anomalie : la métrique est contextuelle. Un profil AppArmor fraîchement posé produit des refus en rafale sans qu'il se passe rien de grave, ce qui interdit un seuil générique.

## Trouver la source

```bash
journalctl -k --since=-1h --no-pager | grep -iE 'apparmor="denied"|avc: *denied'
journalctl -u inquisitor@slow.service --since -1h
```

La première commande refait la lecture de l'agent et nomme le profil, l'opération refusée et le chemin visé. Le journal du tier `slow` confirme le passage du collecteur. Remplacez `1h` par la valeur de `event_window` si vous l'avez changée.

## Faux positif

Aucun faux positif connu. Un profil en cours de mise au point génère des refus légitimes en grand nombre : la métrique n'en tire aucune conclusion, et c'est voulu.
