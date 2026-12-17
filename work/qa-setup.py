import unittest
from unittest.mock import patch
import server

class SetupTests(unittest.TestCase):
    def test_configuration_entrypoint_exists(self):
        self.assertTrue(callable(getattr(server, 'configure_ai', None)))

    def test_started_service_binds_only_to_loopback(self):
        with patch.object(server, 'ollama_status', return_value={'running':False}), \
             patch.object(server, 'ollama_executable', return_value='ollama.exe'), \
             patch.dict(server.os.environ, {'OLLAMA_HOST':'0.0.0.0:11434'}), \
             patch.object(server.subprocess, 'Popen') as process:
            server.start_ollama()
        self.assertEqual(process.call_args.kwargs['env']['OLLAMA_HOST'], '127.0.0.1:11434')

    def test_existing_model_is_reused(self):
        state = {'installed': True, 'running': True, 'models': [server.MODEL]}
        with patch.object(server, 'ollama_status', return_value=state), \
             patch.object(server, 'install_runtime') as install, patch.object(server, 'pull_ollama') as pull:
            server.configure_ai()
            install.assert_not_called()
            pull.assert_not_called()
        self.assertEqual(server.SETUP_STATE['stage'], 'ready')

    def test_missing_runtime_and_model_are_configured_in_order(self):
        states = iter([{'installed':False,'running':False,'models':[]},
                       {'installed':True,'running':False,'models':[]},
                       {'installed':True,'running':True,'models':[]},
                       {'installed':True,'running':True,'models':[server.MODEL]}])
        steps=[]
        with patch.object(server, 'ollama_status', side_effect=lambda:next(states)), \
             patch.object(server, 'install_runtime', side_effect=lambda:steps.append('install')), \
             patch.object(server, 'start_ollama', side_effect=lambda:steps.append('start')), \
             patch.object(server, 'pull_ollama', side_effect=lambda model:steps.append('pull')):
            server.configure_ai()
        self.assertEqual(steps, ['install','start','pull'])
        self.assertEqual(server.SETUP_STATE['stage'], 'ready')

if __name__ == '__main__': unittest.main()
