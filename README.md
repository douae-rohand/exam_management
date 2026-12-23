# Gestion des examens - Module Odoo 20 Community

Module personnalisé `exam_management` pour la gestion et la planification des examens d'un établissement universitaire / école d'ingénieurs.

## Contexte

- Plateforme : Odoo 20 Community
- Nom technique du module : `exam_management`

## Objectif

Centraliser les salles, les intervenants, les épreuves et les sessions d'examens, puis accompagner la préparation d'une session jusqu'à la diffusion des emplois du temps et des affectations de surveillance.

## Périmètre fonctionnel

1. Gestion des salles : capacité, type, indisponibilités, contrôle des conflits.
2. Gestion des intervenants / surveillants : coordonnées, disponibilités, limites de charge, historique des affectations.
3. Gestion des examens : matière, filière, niveau, semestre, horaires, effectif.
4. Planification : créneaux, salles, surveillants, détection des conflits.
5. Affectation manuelle ou assistée des salles et des surveillants.
6. Génération des emplois du temps : PDF, calendrier, tableau filtrable.
7. Notifications aux intervenants : e-mail et notifications internes Odoo.

## Structure du dépôt

```
custom_addons/
├── .gitignore
├── README.md
└── exam_management/
    ├── __init__.py
    └── __manifest__.py
```

## Installation

1. Ajouter le dépôt au `addons_path` dans `odoo.conf` (sans supprimer les chemins
   existants) :

   ```ini
   addons_path = C:\Program Files\Odoo 20.0.20261021\server\odoo\addons,C:\Projet_GI3\odoo_dev\custom_addons
   ```

2. Redémarrer le service Odoo :

   ```powershell
   Restart-Service -Name "odoo*"
   ```

3. Activer le mode développeur, puis **Applications → Mettre à jour la liste des applications**.
4. Rechercher « Gestion des examens » et cliquer sur **Installer**.

## État d'avancement

- [x] Étape 1 — Squelette du module (`__manifest__.py`, `__init__.py`)
- [ ] Étape 2 — Modèles (`exam_room`, `exam_attendant`, `exam_exam`, `exam_session`)
- [ ] Étape 3 — Vues, actions et menus
- [ ] Étape 4 — Contraintes et détection des conflits
- [ ] Étape 5 — Affectation assistée
- [ ] Étape 6 — Emplois du temps et notifications

## Dépendances

`base`, `mail` (voir `exam_management/__manifest__.py`).
