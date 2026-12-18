# -*- coding: utf-8 -*-
"""Pruebas de la huella de hardware y del bloqueo de reanudación entre máquinas."""
import json

import pytest

from cvrplab import maquina


def test_hardware_info_completa():
    hw = maquina.hardware_info()
    assert isinstance(hw['fingerprint'], str) and len(hw['fingerprint']) == 40
    assert hw['logical_cpus'] >= 1
    assert hw['threads_per_core'] >= 1
    assert hw['smt'] == (hw['threads_per_core'] > 1)
    assert hw['arch']
    assert 'cpu_model' in hw and 'quota_cpu_cores' in hw and 'memory_max_bytes' in hw
    assert hw['fingerprint'] == maquina.huella(hw)


def test_guardar_y_comprobar_misma_maquina(tmp_path):
    hw = maquina.hardware_info()
    maquina.comprobar_y_guardar(str(tmp_path), hw)
    data = json.loads((tmp_path / 'maquina.json').read_text(encoding='utf-8'))
    assert data['fingerprint'] == hw['fingerprint']
    assert maquina.leer_guardada(str(tmp_path))['fingerprint'] == hw['fingerprint']
    maquina.comprobar_y_guardar(str(tmp_path), hw)


def test_bloquea_maquina_distinta(tmp_path):
    hw = maquina.hardware_info()
    otra = dict(hw)
    otra['quota_cpu_cores'] = (hw['quota_cpu_cores'] or 1.0) + 1.0
    otra['fingerprint'] = maquina.huella(otra)
    (tmp_path / 'maquina.json').write_text(json.dumps(otra), encoding='utf-8')
    with pytest.raises(RuntimeError, match='hardware es distinto'):
        maquina.comprobar_y_guardar(str(tmp_path), hw)


def test_bloquea_legado_de_otra_maquina(tmp_path):
    hw = maquina.hardware_info()
    trabajo = tmp_path / 'trabajos'
    trabajo.mkdir()
    (trabajo / 'X__M__s0.json').write_text(json.dumps({
        'entorno': {'cpu_count': hw['logical_cpus'] + 1, 'cpu_model': '', 'cuota_cpu_cores': None}
    }), encoding='utf-8')
    with pytest.raises(RuntimeError, match='hardware es distinto'):
        maquina.comprobar_y_guardar(str(tmp_path), hw)
