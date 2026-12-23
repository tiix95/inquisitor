# inquisitor_persistence_boot_image_changed

| | |
|---|---|
| Collecteur | [`persistence`](README.md), tier `slow` |
| Type | gauge |
| Labels | aucun |
| Anomalie | oui |
| Alerte | `InquisitorAnomalyReported` (info) |
| Option | `boot_config_paths`, `boot_image_paths` et `max_hash_bytes` dans `[persistence]` |

## Ce qu'elle mesure

Le nombre d'entrées de la famille « boot » apparues depuis la capture de la
baseline : une configuration de boot dont l'empreinte a changé, ou une image
noyau ou initramfs dont la taille ou la date de modification a changé. La
série n'est émise qu'une fois la baseline capturée. Toute valeur supérieure à
zéro mérite une vérification : un initramfs modifié exécute du code avant
même que le système de fichiers racine soit monté, donc avant tout ce que cet
agent peut observer.

## Alerte associée

Aucune règle dédiée ne couvre cette série. Elle porte le drapeau d'anomalie,
donc elle est reprise par le filet générique `InquisitorAnomalyReported`,
sévérité `info`, `for: 30m`. Ce délai tient compte du fait que la cause la
plus fréquente est une mise à jour de noyau, parfaitement légitime.

```promql
inquisitor_collector_anomalies > 0
```

Le label `collector` vaut alors `persistence` : interrogez les séries
`*_changed` et `*_unexpected` du collecteur pour savoir laquelle a compté.

## Trouver la source

```bash
journalctl -u inquisitor@slow.service --since -1h | grep boot_images
ls -l /boot/vmlinuz-* /boot/initrd.img-* /boot/grub/grub.cfg
python3 -m json.tool /var/lib/inquisitor/baseline/persistence.json
```

Le journal nomme les entrées absentes de la baseline, au plus 20 par run :
l'entrée contient le chemin, et pour une image la taille et le mtime. Le `ls`
confirme ces deux valeurs. La baseline, clé `boot_images`, donne l'état de
référence.

## Faux positif

Une mise à jour du noyau change `/boot/vmlinuz-*`, `/boot/initrd.img-*` et
`grub.cfg` : ce compteur se déclenche à chaque fois. Après avoir vérifié
qu'une mise à jour a bien eu lieu, recapturez la baseline :
`inquisitor baseline --collector persistence`.
