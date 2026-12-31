<?php
/**
 * News.php - News posts, and pages that introduce a feature.
 *
 * Written on the admin panel's News tab. A post without published_at is a
 * draft only admins see. The body is plain text: a blank line starts a new
 * paragraph, "- " makes a list, "# " a heading (postBody() in the portal).
 * Pictures arrive shrunk to JPEG by the admin's browser and are kept in the
 * row: the server has no image library, and the backup then covers them.
 */

require_once __DIR__ . '/bootstrap.php';

class News
{
    const MAX_PICTURE = 1500000;

    /** Titles and first lines, newest first; drafts on top for admins. */
    public static function list(?array $viewer, int $limit = 50): array {
        $admin = $viewer && (int)$viewer['is_admin'] === 1;
        $s = db()->prepare('
            SELECT id, kind, title, body, picture_alt, published_at, updated_at, picture IS NOT NULL AS has_picture
              FROM news_posts ' . ($admin ? '' : 'WHERE published_at IS NOT NULL') . '
             ORDER BY published_at IS NOT NULL, published_at DESC, id DESC LIMIT ' . max(1, min(200, $limit)));
        $s->execute();
        return array_map([self::class, 'shape'], $s->fetchAll());
    }

    public static function get(int $id, ?array $viewer): array {
        $s = db()->prepare('SELECT id, kind, title, body, try_page, picture_alt, published_at, updated_at, picture IS NOT NULL AS has_picture FROM news_posts WHERE id = :i');
        $s->execute([':i' => $id]);
        $p = $s->fetch();
        if (!$p || (!$p['published_at'] && !($viewer && (int)$viewer['is_admin'] === 1))) json_error('This post isn\'t here any more.', 404);
        return self::shape($p);
    }

    private static function shape(array $p): array {
        $p['id'] = (int)$p['id'];
        // The version lets browsers keep a picture for good until it changes.
        $p['picture'] = (int)$p['has_picture'] ? '/api/?action=news_picture&id=' . $p['id'] . '&v=' . strtotime($p['updated_at'] . ' UTC') : null;
        unset($p['has_picture'], $p['updated_at']);
        return $p;
    }

    /** Sends the JPEG and ends the request. A draft's picture is for admins. */
    public static function picture(int $id, ?array $viewer): never {
        $s = db()->prepare('SELECT picture, published_at FROM news_posts WHERE id = :i');
        $s->execute([':i' => $id]);
        $p = $s->fetch();
        if (!$p || $p['picture'] === null || (!$p['published_at'] && !($viewer && (int)$viewer['is_admin'] === 1))) {
            http_response_code(404);
            exit;
        }
        header('Content-Type: image/jpeg');
        header('Content-Length: ' . strlen($p['picture']));
        header('Cache-Control: ' . ($p['published_at'] ? 'public, max-age=31536000, immutable' : 'private, no-store'));
        echo $p['picture'];
        exit;
    }

    /** Add or change a post. $file is the uploaded JPEG, if any. */
    public static function save(int $adminId, int $id, array $in, ?array $file): array {
        $title = mb_substr(trim((string)($in['title'] ?? '')), 0, 100);
        $body  = trim(str_replace("\r", '', (string)($in['body'] ?? '')));
        $try   = preg_match('/^[a-z]{2,20}$/', (string)($in['try_page'] ?? '')) ? $in['try_page'] : null;
        if ($title === '' || $body === '') json_error('A post needs a title and some text.');
        if (mb_strlen($body) > 8000) json_error('That is too long for one post.');

        $picture = null;
        if ($file && ($file['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_NO_FILE) {
            if ($file['error'] !== UPLOAD_ERR_OK || $file['size'] > self::MAX_PICTURE) json_error('The picture is too big.');
            $info = @getimagesize($file['tmp_name']);
            if (!$info || $info[2] !== IMAGETYPE_JPEG) json_error('That file isn\'t a picture we can use.');
            $picture = file_get_contents($file['tmp_name']);
        }

        $pdo = db();
        $row = [':k' => ($in['kind'] ?? '') === 'feature' ? 'feature' : 'news', ':t' => $title, ':b' => $body, ':tp' => $try,
                ':a' => mb_substr(trim((string)($in['picture_alt'] ?? '')), 0, 200)];
        if ($id) {
            $s = $pdo->prepare('SELECT 1 FROM news_posts WHERE id = :i');
            $s->execute([':i' => $id]);
            if (!$s->fetchColumn()) json_error('Post not found', 404);
            $pdo->prepare('UPDATE news_posts SET kind = :k, title = :t, body = :b, try_page = :tp, picture_alt = :a, updated_at = UTC_TIMESTAMP() WHERE id = :i')->execute($row + [':i' => $id]);
        } else {
            $pdo->prepare('INSERT INTO news_posts (kind, title, body, try_page, picture_alt, created_by) VALUES (:k, :t, :b, :tp, :a, :by)')->execute($row + [':by' => $adminId]);
            $id = (int)$pdo->lastInsertId();
        }
        if ($picture !== null || ($in['remove_picture'] ?? '') === '1') {
            $pdo->prepare('UPDATE news_posts SET picture = :p WHERE id = :i')->execute([':p' => $picture, ':i' => $id]);
        }
        return ['id' => $id, 'message' => 'Saved'];
    }

    public static function setPublished(int $id, bool $on): array {
        db()->prepare('UPDATE news_posts SET published_at = ' . ($on ? 'COALESCE(published_at, UTC_TIMESTAMP())' : 'NULL') . ' WHERE id = :i')->execute([':i' => $id]);
        return ['message' => $on ? 'Published' : 'Back to a draft'];
    }

    public static function delete(int $id): array {
        db()->prepare('DELETE FROM news_posts WHERE id = :i')->execute([':i' => $id]);
        return ['message' => 'Deleted'];
    }
}
