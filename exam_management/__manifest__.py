{
    'name': "Gestion des examens",
    'summary': "Module de gestion des examens (squelette).",
    'author': "Projet GI3",
    'license': 'LGPL-3',
    'category': 'Education',
    'version': '20.0.1.0.0',
    'depends': ['base', 'mail'],
    'data': [
        'security/ir.access.csv',
        'views/exam_room_views.xml',
        'views/exam_invigilator_views.xml',
        'views/menuitems.xml',
    ],
    'installable': True,
    'application': True,
}
