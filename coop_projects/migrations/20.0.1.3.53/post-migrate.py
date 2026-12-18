"""Сохранить прежнее основание для уже внесённых денежных вкладов."""


def migrate(cr, version):
    cr.execute("""
        UPDATE coop_project_contribution AS contribution
           SET contribution_basis = project.contribution_basis
          FROM coop_project AS project
         WHERE contribution.project_id = project.id
           AND contribution.kind = 'money'
           AND contribution.contribution_basis IS NULL
    """)
