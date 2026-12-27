import java.io.File

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

// A chave de assinatura fica fora do projeto (pasta jarvis-celular-assinatura, em qualquer pasta acima).
// Sem ela, o APK sai com a chave de teste do Android: instala e funciona igual, só não atualiza por cima do outro.
val pastaChave: File? = generateSequence(rootDir.canonicalFile) { it.parentFile }
    .map { File(it, "jarvis-celular-assinatura") }
    .firstOrNull { File(it, "signing.keystore").isFile }

android {
    namespace = "app.jarvis.ilha"
    compileSdk = 35
    defaultConfig {
        applicationId = "app.jarvis.ilha"
        minSdk = 30
        targetSdk = 35
        versionCode = 13
        versionName = "3.7"
    }
    // direto = instala tocando no arquivo; cabo = também lê mensagens e mexe na tela (o Android só aceita pelo cabo)
    flavorDimensions += "instala"
    productFlavors {
        create("direto") {
            dimension = "instala"
            buildConfigField("boolean", "DIRETO", "true")
            buildConfigField("String", "SEM_TELA", "\"Mexer na tela do celular só funciona na versão do app instalada pelo cabo.\"")
            buildConfigField("String", "SEM_RECADOS", "\"Ler as mensagens só funciona na versão do app instalada pelo cabo.\"")
        }
        create("cabo") {
            dimension = "instala"
            buildConfigField("boolean", "DIRETO", "false")
            buildConfigField("String", "SEM_TELA", "\"Falta ligar “Mexer na tela” no app do Jarvis, em Este celular.\"")
            buildConfigField("String", "SEM_RECADOS", "\"Falta ligar “Ler mensagens” no app do Jarvis, em Este celular.\"")
        }
    }
    signingConfigs {
        if (pastaChave != null) create("jarvis") {
            val info = File(pastaChave, "signing-key-info.txt").readLines()
            fun campo(nome: String) = info.first { it.startsWith(nome) }.substringAfter(":").trim()
            storeFile = File(pastaChave, "signing.keystore")
            storePassword = campo("Key store password")
            keyAlias = "jarvis"
            keyPassword = campo("Key password")
        }
    }
    buildTypes {
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "regras.pro")
            signingConfig = signingConfigs.findByName("jarvis") ?: signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    buildFeatures { buildConfig = true }
    lint { checkReleaseBuilds = false }
}

dependencies {
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    // leitor de QR do Google: abre a tela dele, não pede permissão de câmera
    implementation("com.google.android.gms:play-services-code-scanner:16.1.0")
    testImplementation("junit:junit:4.13.2")
}
