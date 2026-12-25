{
    'name': "Gestion des examens",
    'summary': "Planification et gestion des examens (salles, surveillants, conflits).",
    'author': "Projet GI3",
    'license': 'LGPL-3',
    'category': 'Education',
    'version': '20.0.1.0.0',
    'depends': ['base', 'mail'],
    'data': [
        'security/exam_security.xml',
        'security/ir.access.csv',
        'views/exam_room_views.xml',
        'views/exam_invigilator_views.xml',
        'views/exam_program_views.xml',
        'views/exam_level_views.xml',
        'views/exam_student_group_views.xml',
        'views/exam_session_views.xml',
        'views/exam_exam_views.xml',
        'views/menuitems.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'exam_management/static/src/js/form_controller.js',
        ],
    },
    'installable': True,
    'application': True,
}
