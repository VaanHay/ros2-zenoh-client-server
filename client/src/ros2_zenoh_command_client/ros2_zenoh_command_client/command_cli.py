"""Interactive ROS 2 command publisher for Client Text, Image, Video and Voice."""

import json

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


REQUEST_TOPIC = '/robot_01/request'

VOICE_LANGUAGES = {
    'vi': 'Vietnamese',
    'en': 'English',
    'tw': 'Chinese (Taiwan)',
}


class CommandCLI(Node):

    def __init__(self):
        super().__init__('client_command_cli')

        self.publisher = self.create_publisher(
            String,
            REQUEST_TOPIC,
            10
        )

        # Voice settings used by this CLI session.
        self.voice_enabled = False
        self.voice_language = 'vi'

    def send_command(self, command, text=None, language=None):

        data = {'command': command}

        if text is not None:
            data['text'] = text

        if language is not None:
            data['language'] = language

        if self.publisher.get_subscription_count() == 0:
            print('[WARN] No subscribers on /robot_01/request.', flush=True)
            return False

        self.publisher.publish(
            String(data=json.dumps(data, ensure_ascii=False))
        )

        print(
            f'[SEND] {command}' +
            (f' | text={text}' if text is not None else '') +
            (f' | language={language}' if language is not None else ''),
            flush=True
        )

        return True

    # ==============================================
    # Voice language selection
    # ==============================================

    def select_voice_language(self, language):

        if self.voice_enabled:
            print('[WARN] Stop Voice before changing language.', flush=True)
            return False

        language = language.strip().lower()

        if language not in VOICE_LANGUAGES:
            print('[ERROR] Usage: lang vi | lang en | lang tw', flush=True)
            return False

        if self.send_command('VOICE_LANGUAGE', language=language):
            self.voice_language = language
            print(f'[VOICE] Language selected: {VOICE_LANGUAGES[language]}', flush=True)
            return True

        return False

    # ==============================================
    # Voice ON / OFF
    # ==============================================

    def start_voice(self):

        if self.voice_enabled:
            print('[WARN] Voice is already ON.', flush=True)
            return False

        if self.send_command('VOICE_ON', language=self.voice_language):
            self.voice_enabled = True
            return True

        return False

    def stop_voice(self):

        if not self.voice_enabled:
            print('[WARN] Voice is already OFF.', flush=True)
            return False

        if self.send_command('VOICE_OFF'):
            self.voice_enabled = False
            return True

        return False


def print_help():

    print('''
========================================
          CLIENT COMMAND CLI
========================================

 TEXT
   text <message>    | t <message>

 IMAGE
   image             | i

 VIDEO
   on                | v on
   off               | v off

 VOICE
   lang vi           | Vietnamese
   lang en           | English
   lang tw           | Chinese (Taiwan)
   voice on          | vo on
   voice off         | vo off

 SYSTEM
   help              | h
   exit              | q

========================================
''', flush=True)


def main(args=None):

    rclpy.init(args=args)
    node = CommandCLI()

    try:
        print(f'Command CLI ready: {REQUEST_TOPIC}')
        print_help()

        while rclpy.ok():

            try:
                raw = input('Client >> ').strip()

            except (EOFError, KeyboardInterrupt):
                print()
                break

            if not raw:
                continue

            command, _, rest = raw.partition(' ')
            command = command.lower()
            value = rest.strip().lower()

            # EXIT
            if command in ('exit', 'quit', 'q'):
                break

            # HELP
            elif command in ('help', 'h'):
                print_help()

            # TEXT
            elif command in ('text', 't'):

                message = rest.strip()

                if not message:
                    print('[ERROR] Usage: t <message>')
                else:
                    node.send_command('SEND_TEXT', message)

            # IMAGE
            elif command in ('image', 'i'):
                node.send_command('SEND_IMAGE')

            # VIDEO ON
            elif command == 'on' or (
                command in ('video', 'v') and value == 'on'
            ):
                node.send_command('VIDEO_ON')

            # VIDEO OFF
            elif command == 'off' or (
                command in ('video', 'v') and value == 'off'
            ):
                node.send_command('VIDEO_OFF')

            # VOICE LANGUAGE
            elif command in ('lang', 'language'):
                node.select_voice_language(value)

            # VOICE ON
            elif command in ('voice', 'vo') and value == 'on':
                node.start_voice()

            # VOICE OFF
            elif command in ('voice', 'vo') and value == 'off':
                node.stop_voice()

            else:
                print('[ERROR] Unknown command. Type h.')

    finally:
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()