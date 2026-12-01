# Versão Android — como compilar e instalar

O app Android vive na branch **`feature/versao-mobile-tcc`**, com histórico
independente da `main`: é outro projeto (Kotlin + Gradle), não uma pasta
da versão desktop. Ver a tabela de branches no [`README.md`](../README.md).

## O que o projeto exige

| Item | Versão | Observação |
|---|---|---|
| JDK | 17 | `sourceCompatibility = VERSION_17`, `jvmTarget = "17"` |
| Android SDK | plataforma 34 + build-tools 34.0.0 | `compileSdk = 34`, `targetSdk = 34` |
| Gradle | 8.9 | AGP 8.5.2 |
| Android mínimo no aparelho | 8.0 (API 26) | `minSdk = 26` |

## Pelo Android Studio

Abra a pasta raiz da branch (`File > Open`). O Studio instala o SDK e
baixa o Gradle sozinho. É o caminho mais simples se você já o tem.

## Pela linha de comando

A branch **não versiona** o `gradlew` nem o `gradle-wrapper.jar` — só o
`gradle-wrapper.properties`. Por isso é preciso um Gradle instalado.

```bash
# 1. JDK 17
winget install --id Microsoft.OpenJDK.17

# 2. SDK do Android
winget install --id Google.AndroidCLI
android sdk install 'platforms;android-34' 'build-tools;34.0.0' 'platform-tools'

# 3. Gradle 8.9 (a versão que o wrapper declara)
#    https://services.gradle.org/distributions/gradle-8.9-bin.zip

# 4. Apontar o SDK para o projeto, na raiz da branch
#    ATENÇÃO: barras normais. Em arquivo .properties a barra invertida
#    é escape, e "C:\Users\..." vira caminho inválido.
echo 'sdk.dir=C:/Users/SEU_USUARIO/AppData/Local/Android/Sdk' > local.properties

# 5. Compilar
gradle :app:assembleDebug
```

O APK sai em `app/build/outputs/apk/debug/app-debug.apk` (~22 MB).
A primeira compilação leva alguns minutos, baixando as dependências.

## Instalar no celular

Mais confiável que emulador, e melhor para demonstrar:

1. No aparelho: Configurações → Sobre → tocar 7× em "Número da versão"
   para liberar as opções do desenvolvedor; ativar **Depuração USB**.
2. Ligar por cabo e autorizar o computador quando o aparelho perguntar.
3. `adb install -r app-debug.apk`

Ou copie o APK para o aparelho e instale pelo gerenciador de arquivos,
autorizando "instalar de fontes desconhecidas".

## Emulador

Funciona, mas exige máquina com folga. Em um Core i5 de 4ª geração com
8 GB, a imagem do Android 14 com renderização por software sobe, porém o
processo `system` entra em ANR ("Process system isn't responding")
repetidamente — dá para usar, com paciência, mas não serve para
demonstrar ao vivo.

```bash
android sdk install 'emulator' 'system-images;android-34;google_apis;x86_64' 'cmdline-tools;latest'
avdmanager create avd -n lercomigo -k "system-images;android-34;google_apis;x86_64" -d pixel_5
emulator -avd lercomigo -no-window -gpu swiftshader_indirect -memory 3584 -cores 2
adb install -r app-debug.apk
adb exec-out screencap -p > tela.png
```

Verifique antes se há aceleração: `emulator -accel-check`.

## Pendência conhecida

O rótulo do aplicativo ainda é **"Lector"**, o nome anterior do projeto.
A renomeação para "Ler Comigo" foi feita na versão desktop e o Android
não acompanhou. O nome está escrito direto no manifesto —
`app/src/main/AndroidManifest.xml`, linha 13, `android:label="Lector"` —
e não num recurso de `strings.xml`, então é lá que se corrige. O pacote
continua `com.lector.app`; trocá-lo é outra mudança, bem maior, porque
afeta a identidade da instalação no aparelho.
