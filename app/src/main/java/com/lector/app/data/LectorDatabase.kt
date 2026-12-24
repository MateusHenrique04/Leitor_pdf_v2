package com.lector.app.data

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(entities = [BookEntity::class], version = 3, exportSchema = false)
abstract class LectorDatabase : RoomDatabase() {
    abstract fun bookDao(): BookDao

    companion object {
        @Volatile private var instance: LectorDatabase? = null

        /** v1 -> v2: chave do livro (SHA-256) e momento da última posição, para a sincronização. */
        private val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE books ADD COLUMN bookKey TEXT")
                db.execSQL("ALTER TABLE books ADD COLUMN positionUpdatedAt INTEGER NOT NULL DEFAULT 0")
            }
        }

        /** v2 -> v3: adiciona estante/categoria do livro. */
        private val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL("ALTER TABLE books ADD COLUMN bookshelf TEXT DEFAULT NULL")
            }
        }

        fun get(context: Context): LectorDatabase =
            instance ?: synchronized(this) {
                instance ?: Room.databaseBuilder(
                    context.applicationContext,
                    LectorDatabase::class.java,
                    "lector.db",
                ).addMigrations(MIGRATION_1_2, MIGRATION_2_3).build().also { instance = it }
            }
    }
}
